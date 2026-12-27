
import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status;
    const refreshToken = localStorage.getItem("refresh_token");

    if (
      status !== 401 ||
      !refreshToken ||
      error.config?.url?.startsWith("/auth/")
    ) {
      return Promise.reject(error);
    }

    try {
      const response = await axios.post(
        `${API_BASE_URL}/auth/refresh`,
        { refresh_token: refreshToken }
      );
      localStorage.setItem("access_token", response.data.access_token);
      localStorage.setItem("refresh_token", response.data.refresh_token);

      error.config.headers.Authorization =
        `Bearer ${response.data.access_token}`;
      return api(error.config);
    } catch (refreshError) {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      return Promise.reject(refreshError);
    }
  }
);

// TMDB Movie APIs
export const getPopularMovies = (page = 1) =>
  api.get(`/tmdb/movies/popular?page=${page}`);

export const searchMovies = (query, page = 1) =>
  api.get("/tmdb/movies/search", {
    params: { query, page },
  });

export const getGenres = () =>
  api.get("/tmdb/genres");

export const discoverMovies = (genreId, page = 1) =>
  api.get("/tmdb/movies/discover", {
    params: { genre_id: genreId, page },
  });

export const searchPeople = (query, page = 1) =>
  api.get("/tmdb/people/search", {
    params: { query, page },
  });

export const getPersonMovies = (personId, page = 1) =>
  api.get(`/tmdb/people/${personId}/movies?page=${page}`);

export const getMovieDetails = (movieId) =>
  api.get(`/tmdb/movies/${movieId}`);

// Import TMDB movie into our local PostgreSQL database
export const importMovie = (tmdbId) =>
  api.post(`/titles/import/${tmdbId}`);

export default api;
