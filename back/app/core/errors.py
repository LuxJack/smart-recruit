from fastapi import HTTPException


class BusinessError(HTTPException):
    def __init__(self, message: str, code: int = 400, status_code: int = 400):
        super().__init__(status_code=status_code, detail={"code": code, "message": message})
