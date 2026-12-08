from fastapi import FastAPI

# Create the application. The title shows up on the auto-generated docs page.
app = FastAPI(title="Van Routing Service")


# The line below says: when someone sends a GET request to /health,
# run the function underneath it. GET means "please give me something".
@app.get("/health")
def check_health():
    # Whatever we return is converted to JSON automatically.
    # JSON is the text format programs use to send data to each other.
    return {"status": "ok"}