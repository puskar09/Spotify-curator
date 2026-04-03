from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate
from pydantic import BaseModel, Field
from typing import List
from config import GOOGLE_API_KEY

# Define exactly what JSON structure we expect the LLM to output
class RecommendedTrack(BaseModel):
    title: str = Field(description="The title of the recommended track")
    artist: str = Field(description="The artist of the recommended track")
    reasoning: str = Field(description="Brief reason why this track fits the vibe perfectly")

class VibeAnalysis(BaseModel):
    sub_genre_obsession: str = Field(description="A creative, highly specific name for the user's current music obsession vibe (e.g. 'Late Night Lo-Fi Synth Melancholy')")
    recommendation_queries: List[RecommendedTrack] = Field(description="Similar-but-distinct new songs recommended for this vibe")

# Initialize Gemini Model
# We use gemini-2.5-flash as requested, since older model families were shut down on this endpoint.
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash", 
    google_api_key=GOOGLE_API_KEY, 
    temperature=0.7
)

# Parse output consistently using Pydantic schema
structured_llm = llm.with_structured_output(VibeAnalysis)

prompt_template = PromptTemplate.from_template("""
You are VibeShift, an expert AI music curator.
Analyze the user's last 50 listened tracks on Spotify and identify their current "sub-genre obsession".
Then, curate a playlist of exactly {song_count} similar-but-distinct NEW songs that fit this exact vibe perfectly.
DO NOT recommend any songs that are already in their listening history!
Prioritize songs that are real, well-known tracks — avoid obscure or potentially hallucinated songs.

Here is the user's listening history:
{history}

Identify the specific vibe/sub-genre obsession, and provide exactly {song_count} highly accurate song recommendations.
""")

def analyze_history(tracks: list[dict], song_count: int = 10) -> VibeAnalysis:
    """Takes a list of dicts with 'name' and 'artists' and returns a structured vibe analysis.
    
    Args:
        tracks: Listening history from Spotify.
        song_count: How many songs to recommend (default 10, bot mode uses 20).
    """
    history_str = "\n".join([f"- {t['name']} by {t['artists']}" for t in tracks])
    chain = prompt_template | structured_llm
    result = chain.invoke({"history": history_str, "song_count": song_count})
    return result
