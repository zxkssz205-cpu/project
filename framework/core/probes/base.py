from abc import ABC
from typing import Optional
from framework.core.config.schema import FrameworkConfig

class Probe(ABC):
    """
    Base class for all probes.
    """
    
    def __init__(self, config: Optional[FrameworkConfig] = None) -> None:
        self.config = config
