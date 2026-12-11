
import asyncio
import httpx

from app.core.config import settings


TMDB_BASE_URL = "https://api.themoviedb.org/3"


class TMDBService:

    def __init__(self):
        self.headers = {
            "Authorization": (
                f"Bearer {settings.TMDB_API_READ_ACCESS_TOKEN}"
            ),
            "accept": "application/json"
        }

    async def get(self, endpoint: str, params: dict = None):
        if not settings.TMDB_API_READ_ACCESS_TOKEN:
            raise ValueError("TMDB API token is not configured.")

        for attempt in range(3):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(30.0, connect=15.0),
                    limits=httpx.Limits(
                        max_connections=10,
                        max_keepalive_connections=5
                    ),
                    trust_env=True
                ) as client:

                    response = await client.get(
                        f"{TMDB_BASE_URL}{endpoint}",
                        headers=self.headers,
                        params=params
                    )

                    response.raise_for_status()
                    return response.json()

            except (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout
            ):
                if attempt == 2:
                    raise

                await asyncio.sleep(attempt + 1)

    async def search_movies(self, query: str, page: int = 1):
        return await self.get(
            "/search/movie",
            {"query": query, "page": page}
        )

    async def get_popular_movies(self, page: int = 1):
        return await self.get(
            "/movie/popular",
            {"page": page}
        )

    async def get_genres(self):
        return await self.get("/genre/movie/list")

    async def discover_movies(
        self,
        genre_id: int = None,
        page: int = 1
    ):
        params = {"page": page}

        if genre_id is not None:
            params["with_genres"] = genre_id

        return await self.get("/discover/movie", params)

    async def search_people(self, query: str, page: int = 1):
        return await self.get(
            "/search/person",
            {"query": query, "page": page}
        )

    async def get_person_movies(self, person_id: int, page: int = 1):
        return await self.get(
            f"/person/{person_id}/movie_credits"
        )

    async def get_movie_details(self, movie_id: int):
        data = await self.get(
            f"/movie/{movie_id}",
            {"append_to_response": "videos,credits"}
        )

        videos = data.get("videos", {}).get("results", [])

        trailers = [
            video for video in videos
            if video.get("site") == "YouTube"
            and video.get("type") == "Trailer"
        ]

        official_trailer = next(
            (video for video in trailers if video.get("official")),
            None
        )

        selected_trailer = official_trailer or (
            trailers[0] if trailers else None
        )

        data["trailer"] = selected_trailer

        data["trailer_url"] = (
            f"https://www.youtube.com/embed/{selected_trailer['key']}"
            if selected_trailer else None
        )

        return data


tmdb_service = TMDBService()
