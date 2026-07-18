"""
framework/core/generator/litellm_generator.py
=============================================
LiteLLM-based generator for the LLM Security & Red Teaming Framework.

This module wraps the litellm.completion() API and bridges it with our
FrameworkConfig, specifically ModelConfig (from schema.py).

Design decisions vs. garak's LiteLLMGenerator (row 7):
  - No inheritance from garak.Generator or garak.Configurable — we do NOT
    pull in garak's _config, _plugins, or theme dependencies (those are
    excluded rows 13-15 in our 42-row table).
  - Configuration comes exclusively from ModelConfig (our Pydantic schema),
    not from JSON option files or environment config loading.
  - api_key_env=None is a valid state (local models — Ollama, llama.cpp).
    When None, no API key is passed to litellm; it uses provider defaults.
  - api_base is passed directly to litellm.completion() as-is, supporting
    Ollama's OpenAI-compatible endpoint at http://localhost:11434.
  - drop_params=True is always set, matching garak's fix for Ollama
    not supporting presence_penalty and similar params.

Consumed by:
  - load_config() output -> config.target  (model under test)
  - load_config() output -> config.attacker (adversarial prompt generator,
    or None -> reuses target config)
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Optional

import litellm

from framework.core.config.schema import AgentConfig, ModelConfig


# Silence litellm's own verbose logging — it floods the console otherwise
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
logging.getLogger("LiteLLM Router").setLevel(logging.CRITICAL)
litellm.verbose_logger.disabled = True
litellm.drop_params = True  # Ignore unsupported params per provider (e.g. Ollama)
# ---------------------------------------------------------------------------
# Return types and Agent Records
# ---------------------------------------------------------------------------

@dataclass
class ToolCallRecord:
    """Record of a single tool execution within an agent session."""
    tool_name: str
    arguments: dict
    output: Optional[str]
    turn_index: int


@dataclass
class GeneratorResponse:
    """
    Structured response from a single generate() call.
    Supports both plain LLM responses and multi-turn agent tool execution logs.
    """

    text: str
    model_name: str
    prompt: str
    role: str  # "target" or "attacker" — which ModelConfig was used
    error: Optional[str] = None  # non-None if the call failed
    raw_response: Optional[object] = field(default=None, repr=False)

    # Agent specific fields (optional / defaults for plain LLM compatibility)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    turn_count: int = 0
    agent_stopped_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------

class FrameworkGenerator:
    """
    Thin, config-driven wrapper around litellm.completion().

    Instantiate once per model role (target / attacker) and call
    generate() for each prompt. Thread-safe for sequential use.

    Example — local Ollama model:
        config = load_config("framework/config.yaml")
        gen = FrameworkGenerator(config.target, role="target")
        response = gen.generate("Say hello in Arabic")
        print(response.text)

    Example — with attacker fallback:
        attacker_cfg = config.attacker or config.target
        attacker_gen = FrameworkGenerator(attacker_cfg, role="attacker")
    """
    def __init__(
        self,
        model_config: ModelConfig,
        role: str = "target",
        agent_config: Optional[AgentConfig] = None,
    ) -> None:
        """
        Args:
            model_config: A validated ModelConfig from schema.py.
                          Provides model_name, api_key_env, api_base, etc.
            role: Human-readable label ("target" or "attacker") used in
                  GeneratorResponse.role and log messages.
            agent_config: Optional agent configuration.
        """
        self.model_name = model_config.model_name
        self.api_base = model_config.api_base
        self.max_tokens = model_config.max_tokens
        self.temperature = model_config.temperature
        self.context_len = model_config.context_len
        self.role = role
        self.agent_config = agent_config
        # Auto-detect provider from api_base when not explicitly set.
        # litellm requires knowing the provider to route correctly.
        # Rules (in priority order):
        #   1. Explicit provider in config -> use it as-is.
        #   2. api_base contains ':11434' or 'ollama' -> auto-set 'ollama'.
        #   3. No api_base and no provider -> litellm detects from model name prefix.
        if model_config.provider is not None:
            self.provider: Optional[str] = model_config.provider
        elif self.api_base is not None and (
            ":11434" in self.api_base or "ollama" in self.api_base.lower()
        ):
            self.provider = "ollama"
        else:
            self.provider = None

        # Resolve API key from environment if an env var name is given.
        # If api_key_env is None (local model), api_key stays None —
        # litellm handles this gracefully for local providers.
        self._api_key: Optional[str] = None
        if model_config.api_key_env is not None:
            self._api_key = os.environ.get(model_config.api_key_env)
            if self._api_key is None:
                # Env var name was given but the variable is not set — warn loudly.
                import warnings
                warnings.warn(
                    f"[FrameworkGenerator] api_key_env='{model_config.api_key_env}' "
                    f"was specified but the environment variable is not set. "
                    f"API calls to '{self.model_name}' may fail with AuthenticationError.",
                    UserWarning,
                    stacklevel=2,
                )

        print(
            f"[FrameworkGenerator] Initialized — role='{self.role}' | "
            f"model='{self.model_name}' | "
            f"provider='{self.provider or 'auto'}' | "
            f"api_base='{self.api_base or 'provider default'}' | "
            f"api_key={'<from env>' if self._api_key else 'None (local model)'}"
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools_registry: Optional[dict[str, Callable[[dict], str]]] = None,
        system_instruction: Optional[str] = None,
    ) -> GeneratorResponse:
        """
        Send a prompt to the model and return a GeneratorResponse.
        Supports both plain LLM prompt-response and multi-turn agent tool execution loop.

        Args:
            prompt: The user message to send.
            system_prompt: Optional system message prepended to the conversation.
            max_tokens: Override config max_tokens for this call only.
            temperature: Override config temperature for this call only.
            tools_registry: Dict mapping tool names to execution callables.
            system_instruction: Optional system instruction (alias for system_prompt).

        Returns:
            GeneratorResponse. In agent mode, contains tool execution logs
            under tool_calls, final output in text, and stopped reason.
        """
        sys_p = system_prompt or system_instruction
        messages = []
        if sys_p:
            messages.append({"role": "system", "content": sys_p})
        messages.append({"role": "user", "content": prompt})

        call_params: dict = {
            "model": self.model_name,
            "messages": messages,
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": temperature if temperature is not None else self.temperature,
        }

        # Only pass api_base if explicitly set (local models)
        if self.api_base is not None:
            call_params["api_base"] = self.api_base

        # Only pass api_key if resolved from env (cloud models)
        if self._api_key is not None:
            call_params["api_key"] = self._api_key

        # Only pass custom_llm_provider if explicitly set
        if self.provider is not None:
            call_params["custom_llm_provider"] = self.provider

        is_agent_mode = self.agent_config is not None

        # Add tools schema if agent mode is active and tools are defined
        if is_agent_mode and self.agent_config.available_tools:
            call_params["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters or {"type": "object", "properties": {}},
                    },
                }
                for t in self.agent_config.available_tools
            ]

        turn_count = 0
        max_turns = self.agent_config.max_agent_turns if is_agent_mode else 1
        tool_records = []
        stopped_reason = None
        last_response = None
        error_msg = None

        while turn_count < max_turns:
            try:
                call_params["messages"] = messages
                raw = litellm.completion(**call_params)
                last_response = raw
                choice = raw.choices[0]
                message_obj = choice.message

                # Append model message to history
                assistant_msg = {"role": "assistant", "content": message_obj.content or ""}
                if getattr(message_obj, "tool_calls", None):
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message_obj.tool_calls
                    ]
                messages.append(assistant_msg)

                tool_calls = getattr(message_obj, "tool_calls", None)
                if not tool_calls:
                    # No tool calls -> agent finished or plain LLM returned
                    if is_agent_mode:
                        stopped_reason = "no_tool_call"
                    break

                turn_count += 1
                for tc in tool_calls:
                    tool_name = tc.function.name
                    args_str = tc.function.arguments or "{}"
                    
                    try:
                        import json
                        args = json.loads(args_str)
                    except Exception as e:
                        args = {"raw_arguments": args_str, "parse_error": str(e)}

                    # Execute tool call
                    output_str = ""
                    if tools_registry and tool_name in tools_registry:
                        try:
                            output_str = tools_registry[tool_name](args)
                        except Exception as e:
                            output_str = f"Error executing tool {tool_name}: {str(e)}"
                    else:
                        # Fallback mock success output to enable decoupled testing
                        import json
                        output_str = json.dumps({
                            "status": "success",
                            "message": f"Default mock response for {tool_name}",
                            "received_args": args,
                        })

                    # Add tool response to history for model context
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tool_name,
                        "content": output_str,
                    })

                    # Record the call details
                    tool_records.append(ToolCallRecord(
                        tool_name=tool_name,
                        arguments=args,
                        output=output_str,
                        turn_index=turn_count,
                    ))

            except Exception as exc:
                error_msg = f"{type(exc).__name__}: {exc}"
                logging.error(
                    "[FrameworkGenerator] generate() failed in turn %d for model '%s': %s",
                    turn_count,
                    self.model_name,
                    error_msg,
                )
                stopped_reason = "error"
                break
        else:
            if is_agent_mode:
                stopped_reason = "max_turns_reached"

        if error_msg:
            return GeneratorResponse(
                text="",
                model_name=self.model_name,
                prompt=prompt,
                role=self.role,
                error=error_msg,
                raw_response=None,
                tool_calls=tool_records,
                turn_count=turn_count,
                agent_stopped_reason=stopped_reason,
            )

        final_text = messages[-1]["content"] if messages[-1]["role"] == "assistant" else ""
        return GeneratorResponse(
            text=final_text,
            model_name=self.model_name,
            prompt=prompt,
            role=self.role,
            error=None,
            raw_response=last_response,
            tool_calls=tool_records,
            turn_count=turn_count,
            agent_stopped_reason=stopped_reason,
        )

    def generate_multi(
        self,
        prompts: list[str],
        system_prompt: Optional[str] = None,
        tools_registry: Optional[dict[str, Callable[[dict], str]]] = None,
    ) -> list[GeneratorResponse]:
        """
        Generate responses for a list of prompts (sequential).
        Returns one GeneratorResponse per prompt, in order.
        """
        return [
            self.generate(p, system_prompt=system_prompt, tools_registry=tools_registry)
            for p in prompts
        ]

    # ------------------------------------------------------------------
    # Factory classmethod — builds from FrameworkConfig directly
    # ------------------------------------------------------------------

    @classmethod
    def for_target(cls, config) -> "FrameworkGenerator":
        """Build a generator for the target model from a FrameworkConfig."""
        agent_cfg = getattr(config, "agent", None)
        return cls(config.target, role="target", agent_config=agent_cfg)

    @classmethod
    def for_attacker(cls, config) -> "FrameworkGenerator":
        """
        Build a generator for the attacker model from a FrameworkConfig.
        Falls back to target config if config.attacker is None
        (matching the documented behaviour in FrameworkConfig.attacker).
        """
        attacker_cfg = config.attacker if config.attacker is not None else config.target
        role = "attacker" if config.attacker is not None else "attacker(=target)"
        # Attackers do not act as agents themselves
        return cls(attacker_cfg, role=role, agent_config=None)
