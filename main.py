from fastapi import FastAPI

app = FastAPI(title="ShiftOS")

@app.get("/")
def home():
    return {"message": "ShiftOS is operational"}
