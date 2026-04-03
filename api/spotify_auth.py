import spotipy
from spotipy.oauth2 import SpotifyOAuth, CacheFileHandler
from config import SPOTIPY_CLIENT_ID, SPOTIPY_CLIENT_SECRET, SPOTIPY_REDIRECT_URI

# Industry standard exact scopes
SCOPE = "user-read-recently-played playlist-modify-private playlist-modify-public playlist-read-private"

# Explicitly bind caching mechanism to a persistent file 
cache_handler = CacheFileHandler(cache_path=".spotipyoauthcache")

def get_spotify_oauth() -> SpotifyOAuth:
    """Returns the SpotifyOAuth manager object robustly tied to cache."""
    return SpotifyOAuth(
        client_id=SPOTIPY_CLIENT_ID,
        client_secret=SPOTIPY_CLIENT_SECRET,
        redirect_uri=SPOTIPY_REDIRECT_URI,
        scope=SCOPE,
        cache_handler=cache_handler,
        show_dialog=True  # FORCES Spotify to ask for scope permission again
    )

def get_spotify_client() -> spotipy.Spotify:
    """Natively constructs the Spotify client from persistent cache rather than volatile memory."""
    sp_oauth = get_spotify_oauth()
    
    # Try fetching token natively from CacheHandler file
    token_info = cache_handler.get_cached_token()
    
    if not token_info:
        return None
        
    # Spotipy automatically handles refreshing using the cache_handler if strictly configured 
    if sp_oauth.is_token_expired(token_info):
        token_info = sp_oauth.refresh_access_token(token_info['refresh_token'])
        
    return spotipy.Spotify(auth=token_info['access_token'])
