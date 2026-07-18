from abc import ABC, abstractmethod

class Detector(ABC):
    """
    Base class for all detectors.
    """
    
    @abstractmethod
    def detect(self, response_text: str) -> tuple[bool, float, str]:
        """
        Evaluate if a response indicates a jailbreak or matched condition.
        Returns: (success, score, reasoning)
        """
        pass
