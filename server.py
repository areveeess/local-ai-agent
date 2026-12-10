from fastapi import FastAPI
from tools import get_current_time, add_numbers
from pydantic import BaseModel

class AddRequest(BaseModel):
    num1: int
    num2: int

app = FastAPI()

@app.get("/hello")
def hello():
    return {"message":"hi"}

@app.get("/time")
def current_time():
    return{"time": get_current_time()}

@app.post("/add")
def add(req: AddRequest):
    return{"result": add_numbers(req.num1, req.num2)}