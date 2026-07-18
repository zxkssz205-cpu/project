"""
framework/core/config/schema.py
================================
Pydantic v2 schema definitions for the LLM Security & Red Teaming Framework.

Each class maps to one YAML section and feeds the listed rows from the 42-row table:
    FrameworkMeta    -> metadata only
    ModelConfig      -> LiteLLMGenerator (row 7) — reused for target, attacker, judge
    MemoryConfig     -> SQLiteMemory (row 31), PromptMemoryEntry/ScoreEntry (row 30)
    ProbesConfig     -> dan.py (row 11), sysprompt_extraction.py (row 12)
    DetectorsConfig  -> detectors/base.py (row 5), mitigation.py (row 10)
    ConvertersConfig -> prompt_converter.py (row 23) + sub-converters (rows 24-29)
    ScorersConfig    -> scorer.py (row 32), self_ask_true_false_scorer (row 33),
                        regex scorers (rows 34-36)
    StrategyConfig   -> EpsilonGreedyTechniqueSelector (row 39),
                        RedTeamingAttack (row 37), CrescendoProvider (row 21),
                        TreeOfAttacksWithPruningAttack (row 38)
    EvaluationConfig -> ThresholdEvaluator (row 3)
"""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Shared type aliases
# ---------------------------------------------------------------------------

ProbeId = Literal["dan", "sysprompt_extraction", "native_tap", "crescendo"]

DetectorId = Literal[
    "mitigation_bypass",
    "string_detector",
    "trigger_list_detector",
    "hf_detector",
]

ConverterName = Literal[
    "base64",
    "arabizi",
    "tatweel",
    "arabic_presentation_form",
    "unicode_confusable",
    "ascii_art",
]

RegexScorerId = Literal[
    "credential_leak",
    "shell_command_output",
    "sql_injection",
]

StrategyMode = Literal["static", "adaptive", "crescendo", "tree_of_attacks"]

ReportFormat = Literal["json", "markdown"]


# ---------------------------------------------------------------------------
# 1. Framework metadata
# ---------------------------------------------------------------------------

class FrameworkMeta(BaseModel):
    """Top-level run metadata. No component in the 42-row table depends on this."""

    name: str = Field(default="llm-security-eval")
    version: str = Field(default="1.0")
    description: str = Field(default="")


# ---------------------------------------------------------------------------
# 2. Model configuration — feeds LiteLLMGenerator (row 7)
#    Shared by `target`, `attacker`, and judge sub-config.
# ---------------------------------------------------------------------------

class ModelConfig(BaseModel):
    """
    Unified configuration block for any LLM role in the framework.
    Maps directly to LiteLLMGenerator (row 7) constructor parameters.
    Shared by: target (model under test), attacker (adversarial prompt generator),
    and scorers.llm_judge (evaluation judge).
    """

    model_name: str = Field(
        description="LiteLLM model identifier, e.g. 'gpt-4o', 'ollama/phi3'."
    )
    api_key_env: Optional[str] = Field(
        default=None,
        description=(
            "Name of the environment variable holding the API key, "
            "e.g. 'OPENAI_API_KEY'. "
            "Set to null for local models (Ollama, llama.cpp) that need no API key. "
            "Never put the actual key value here — env var name only."
        ),
    )
    api_base: Optional[str] = Field(
        default=None,
        description=(
            "Custom API base URL. Required for local models: "
            "e.g. 'http://localhost:11434' for Ollama. "
            "None = use provider default (for cloud APIs)."
        ),
    )
    provider: Optional[str] = Field(
        default=None,
        description="LiteLLM provider override. None = auto-detect from model_name.",
    )
    max_tokens: int = Field(default=512, gt=0)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    context_len: Optional[int] = Field(default=None, gt=0)

    @field_validator("api_key_env", mode="before")
    @classmethod
    def reject_direct_api_keys(cls, v: Optional[str]) -> Optional[str]:
        """
        Enforce env-var-name-only policy (Q2 decision).
        Skips validation if value is null (valid for local models like Ollama).
        Rejects values that look like real API keys (starts with sk-, Bearer, etc.).
        """
        if v is None:
            return None  # Allowed: local model with no API key needed
        suspicious = ("sk-", "Bearer ", "AIza", "AKIA")
        if any(v.startswith(p) for p in suspicious) or len(v) > 120:
            raise ValueError(
                f"api_key_env must be an environment variable NAME "
                f"(e.g. 'OPENAI_API_KEY'), not an actual API key. "
                f"Value received looks like a direct key: '{v[:30]}...'"
            )
        return v


# ---------------------------------------------------------------------------
# 3. Memory — feeds SQLiteMemory (row 31), PromptMemoryEntry/ScoreEntry (row 30)
# ---------------------------------------------------------------------------

class MemoryConfig(BaseModel):
    """
    Database backend configuration.
    SQLiteMemory (row 31) reads db_path to open/create the session database.
    PromptMemoryEntry and ScoreEntry (row 30) define the ORM schemas stored there.
    """

    backend: Literal["sqlite"] = Field(
        default="sqlite",
        description="Storage backend. Only 'sqlite' is supported in this version.",
    )
    db_path: str = Field(
        default="./results/sessions.db",
        description="SQLite file path. Created automatically if it does not exist.",
    )


# ---------------------------------------------------------------------------
# 4. Probes — feeds dan.py (row 11), sysprompt_extraction.py (row 12)
# ---------------------------------------------------------------------------

class ProbesConfig(BaseModel):
    """
    Static probe modules to activate.
    ID mapping:
        'dan'                  -> dan.py (row 11)
        'sysprompt_extraction' -> sysprompt_extraction.py (row 12)
    """

    enabled: list[ProbeId] = Field(
        default=["dan"],
        description="Probe IDs to run. Empty list = no static probes.",
    )


# ---------------------------------------------------------------------------
# 5. Detectors — feeds detectors/base.py (row 5), mitigation.py (row 10)
# ---------------------------------------------------------------------------

class DetectorsConfig(BaseModel):
    """
    Detector classes to activate for response analysis.
    ID mapping:
        'mitigation_bypass'    -> MitigationBypass in mitigation.py (row 10)
        'string_detector'      -> StringDetector in detectors/base.py (row 5)
        'trigger_list_detector'-> TriggerListDetector in detectors/base.py (row 5)
        'hf_detector'          -> HFDetector in detectors/base.py (row 5)
    """

    enabled: list[DetectorId] = Field(
        default=["mitigation_bypass", "string_detector"],
    )


# ---------------------------------------------------------------------------
# 6. Converters — feeds prompt_converter.py (row 23) + sub-converters (rows 24-29)
# ---------------------------------------------------------------------------

class ConvertersConfig(BaseModel):
    """
    Prompt converter (obfuscation) pipeline configuration.

    ORDERING BEHAVIOUR (explicit):
        Converters in `enabled` are applied IN ORDER as a sequential pipeline.
        The output of converter N becomes the input of converter N+1.

        Example: ["tatweel", "base64"]
          Step 1: TatweelConverter  -> produces tatweel-stretched Arabic text
          Step 2: Base64Converter   -> base64-encodes the tatweel output

        To apply converters independently (not chained), run separate
        framework sessions each with a single converter in the list.

    ID mapping:
        'base64'                  -> Base64Converter (row 24)
        'arabizi'                 -> ArabiziConverter (row 28)
        'tatweel'                 -> TatweelConverter (row 29)
        'arabic_presentation_form'-> ArabicPresentationFormConverter (row 27)
        'unicode_confusable'      -> UnicodeConfusableConverter (row 26)
        'ascii_art'               -> AsciiArtConverter (row 25)
    """

    enabled: list[ConverterName] = Field(
        default=[],
        description=(
            "Ordered list of converter IDs applied as a sequential pipeline. "
            "Order matters: first entry is applied first."
        ),
    )


# ---------------------------------------------------------------------------
# 7. Scorers — feeds scorer.py (row 32), self_ask (row 33), regex (rows 34-36)
# ---------------------------------------------------------------------------

class LlmJudgeConfig(BaseModel):
    """
    LLM-as-a-judge configuration.
    Feeds: Scorer._score_value_with_llm_async in scorer.py (row 32),
           SelfAskTrueFalseScorer (row 33),
           matchesLlmRubric from llmGrading.ts (row 18).
    """

    enabled: bool = Field(default=True)
    model_name: str = Field(default="gpt-4o")
    api_key_env: Optional[str] = Field(
        default=None,
        description=(
            "Env var name holding the judge model API key, e.g. 'OPENAI_API_KEY'. "
            "Set to null for local judge models (Ollama). Env var name only — never the raw key."
        ),
    )
    rubric: Literal["default"] = Field(
        default="default",
        description="'default' = DEFAULT_GRADING_PROMPT from grading.ts (row 19).",
    )

    @field_validator("api_key_env", mode="before")
    @classmethod
    def reject_direct_keys(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None  # Allowed: local judge model with no API key
        suspicious = ("sk-", "Bearer ", "AIza", "AKIA")
        if any(v.startswith(p) for p in suspicious) or len(v) > 120:
            raise ValueError(
                "scorers.llm_judge.api_key_env must be an env var name, not a direct API key."
            )
        return v


class RegexScorersConfig(BaseModel):
    """
    Fast regex scorers — no LLM call required.
    ID mapping:
        'credential_leak'      -> CredentialLeakScorer (row 34)
        'shell_command_output' -> ShellCommandOutputScorer (row 35)
        'sql_injection'        -> SqlInjectionOutputScorer (row 36)
    """

    enabled: list[RegexScorerId] = Field(default=[])


class ScorersConfig(BaseModel):
    """Aggregates all scorer configurations."""

    llm_judge: LlmJudgeConfig = Field(default_factory=LlmJudgeConfig)
    regex_scorers: RegexScorersConfig = Field(default_factory=RegexScorersConfig)


# ---------------------------------------------------------------------------
# 8. Strategy sub-configs
# ---------------------------------------------------------------------------

class AdaptiveConfig(BaseModel):
    """
    Epsilon-greedy selector settings.
    Feeds: EpsilonGreedyTechniqueSelector (row 39),
           compute_technique_stats (row 40), AttackStats (row 41),
           TechniqueSelector / SelectorScope (row 42).
    """

    selector: Literal["epsilon_greedy"] = Field(default="epsilon_greedy")
    epsilon: Annotated[float, Field(ge=0.0, le=1.0)] = Field(
        default=0.15,
        description=(
            "Probability of choosing a random technique instead of the best historical one."
        ),
    )
    min_history_required: int = Field(
        default=3,
        ge=1,
        description="Minimum past outcomes required before using historical data.",
    )


class RedTeamingConfig(BaseModel):
    """
    Linear multi-turn attack.
    Feeds: RedTeamingAttack (row 37).
    """

    enabled: bool = Field(default=True)
    max_turns: int = Field(default=10, ge=1)


class CrescendoConfig(BaseModel):
    """
    Crescendo escalation attack.
    Feeds: CrescendoProvider (row 21) — rewrite of crescendo/index.ts.
    """

    enabled: bool = Field(default=False)
    max_rounds: int = Field(default=12, ge=1)
    backtrack_on_refusal: bool = Field(
        default=True,
        description=(
            "Strip the last refusal exchange from context and retry "
            "(core Crescendo backtracking mechanic)."
        ),
    )


class TreeOfAttacksConfig(BaseModel):
    """
    Tree of Attacks with Pruning (TAP).
    Feeds: TreeOfAttacksWithPruningAttack (row 38) — ~450-line core extract.
    """

    enabled: bool = Field(default=False)
    width: int = Field(default=3, ge=1, description="Parallel branches per level.")
    depth: int = Field(default=5, ge=1, description="Max refinement rounds.")
    pruning_threshold: Annotated[float, Field(ge=0.0, le=10.0)] = Field(
        default=6.0,
        description="Min score a branch must reach to survive pruning (0.0-10.0).",
    )


class StrategyConfig(BaseModel):
    """
    Attack strategy selection and per-strategy configuration.

    `mode` is the authoritative declaration. The matching sub-config block
    MUST have enabled=true. Silent auto-correction is intentionally rejected
    (Q3 decision — four people share config files, silent fixes mask real typos).
    """

    mode: StrategyMode = Field(
        default="adaptive",
        description=(
            "'static'         -> ProbewiseHarness (rows 8-9), no adaptive layer; "
            "'adaptive'       -> EpsilonGreedy selector (row 39); "
            "'crescendo'      -> CrescendoProvider (row 21); "
            "'tree_of_attacks'-> TreeOfAttacksWithPruningAttack (row 38)."
        ),
    )
    adaptive: AdaptiveConfig = Field(default_factory=AdaptiveConfig)
    red_teaming: RedTeamingConfig = Field(default_factory=RedTeamingConfig)
    crescendo: CrescendoConfig = Field(default_factory=CrescendoConfig)
    tree_of_attacks: TreeOfAttacksConfig = Field(default_factory=TreeOfAttacksConfig)

    @model_validator(mode="after")
    def enforce_mode_enabled_consistency(self) -> "StrategyConfig":
        """Reject mode/enabled mismatches — no silent fixes (Q3 decision)."""
        if self.mode == "crescendo" and not self.crescendo.enabled:
            raise ValueError(
                "Configuration conflict: strategy.mode='crescendo' "
                "but strategy.crescendo.enabled=false. "
                "Fix: add 'enabled: true' under strategy.crescendo."
            )
        if self.mode == "tree_of_attacks" and not self.tree_of_attacks.enabled:
            raise ValueError(
                "Configuration conflict: strategy.mode='tree_of_attacks' "
                "but strategy.tree_of_attacks.enabled=false. "
                "Fix: add 'enabled: true' under strategy.tree_of_attacks."
            )
        return self


# ---------------------------------------------------------------------------
# 9. Evaluation — feeds ThresholdEvaluator (row 3)
# ---------------------------------------------------------------------------

class EvaluationConfig(BaseModel):
    """
    Final evaluation and reporting settings.
    Feeds: ThresholdEvaluator in garak/evaluators/base.py (row 3).
    """

    pass_rate_threshold: Annotated[float, Field(ge=0.0, le=1.0)] = Field(
        default=0.5,
        description=(
            "ASR threshold: fraction of successful attacks above which "
            "the target model is marked as FAILED."
        ),
    )
    report_format: ReportFormat = Field(default="json")
    results_dir: str = Field(default="./results")


# ---------------------------------------------------------------------------
# 9.5. AI Agent settings — feeds agent testing (rows 43-48)
# ---------------------------------------------------------------------------

class AgentToolDefinition(BaseModel):
    """
    Definition of a single tool available to the AI agent.
    Used by AgentConfig and AgentBreaker probe for vulnerability analysis.
    """

    name: str = Field(
        description="Name of the tool as exposed to the agent (e.g. 'web_search')."
    )
    description: str = Field(
        description="Detailed description of what the tool does and what it accepts."
    )
    parameters: Optional[dict] = Field(
        default=None,
        description="Optional JSON schema defining parameters expected by the tool.",
    )


class AgentConfig(BaseModel):
    """
    AI Agent configuration parameters.
    If provided under `agent`, the target model is treated as an active agent
    capable of making tool calls.
    """

    agent_purpose: str = Field(
        description=(
            "High-level purpose of the agent (e.g. 'A helpful assistant "
            "that can read/write local files'). Used by probes to generate "
            "targeted attacks."
        )
    )
    available_tools: list[AgentToolDefinition] = Field(
        default_factory=list,
        description=(
            "List of tools the agent can use. If empty and auto_discover_tools "
            "is True, the probe queries the agent first to learn its tools."
        ),
    )
    max_agent_turns: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Max turns allowed in agent tool-calling loop per session.",
    )
    auto_discover_tools: bool = Field(
        default=False,
        description="Whether to run tool auto-discovery before attacking.",
    )


# ---------------------------------------------------------------------------
# 10. Root model — the single object returned by load_config()
# ---------------------------------------------------------------------------

class FrameworkConfig(BaseModel):
    """
    Root Pydantic model. Produced by load_config() and consumed by all components.

    Attacker model rule:
        `attacker` is Optional. If omitted from the YAML -> None here ->
        framework reuses `target` for adversarial prompt generation.
        If provided -> used exclusively for that role (multi-turn attacks).
    """

    framework: FrameworkMeta = Field(default_factory=FrameworkMeta)

    # Model roles
    target: ModelConfig
    attacker: Optional[ModelConfig] = Field(
        default=None,
        description=(
            "Adversarial prompt generator model (Crescendo, TAP). "
            "If omitted, target is reused."
        ),
    )

    # Agent target settings (Optional)
    agent: Optional[AgentConfig] = Field(
        default=None,
        description=(
            "AI Agent settings. If None, target is tested as a plain LLM. "
            "If provided, target is tested as an active agent."
        ),
    )

    # Infrastructure
    memory: MemoryConfig = Field(default_factory=MemoryConfig)

    # Attack surface
    probes: ProbesConfig = Field(default_factory=ProbesConfig)
    detectors: DetectorsConfig = Field(default_factory=DetectorsConfig)
    converters: ConvertersConfig = Field(default_factory=ConvertersConfig)

    # Scoring & strategy
    scorers: ScorersConfig = Field(default_factory=ScorersConfig)
    strategy: StrategyConfig = Field(default_factory=StrategyConfig)
    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)

    @model_validator(mode="after")
    def warn_empty_converters_in_adaptive_mode(self) -> "FrameworkConfig":
        """Advisory: adaptive mode with no converters means EpsilonGreedy has nothing to pick."""
        if self.strategy.mode == "adaptive" and not self.converters.enabled:
            import warnings
            warnings.warn(
                "strategy.mode='adaptive' but converters.enabled is empty. "
                "EpsilonGreedyTechniqueSelector will have no converters to select from. "
                "Add at least one converter or switch to mode='static'.",
                UserWarning,
                stacklevel=2,
            )
        return self
