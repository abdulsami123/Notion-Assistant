from subconscious import Subconscious
from dotenv import load_dotenv
import os

# Load environment variables from the .env file
load_dotenv()


client = Subconscious(api_key=os.getenv("SUBCONSCIOUS_API_KEY"))

run = client.run(
    engine="tim-large",
    input={
        "instructions": """if I give you a json input detailing the damages in  a car can you gie me an estimate of how much it would take to repair.""",
        "tools": [{"type": "platform", "id": "exa_search"}],
    },
    options={"await_completion": True},
)

print(run.result.answer)
