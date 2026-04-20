class GenerationError(Exception):
    pass

class UnexpectedFormatError(GenerationError):

    def __init__(self, message: str):
        super().__init__(message)
        self.detail = message
