
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/authContextValue";
import {
  getPopularMovies,
  searchMovies,
  getGenres,
  discoverMovies,
  searchPeople,
  getPersonMovies,
  getMovieDetails,
  importMovie,
} from "../services/api";

const IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500";

function MovieDiscovery() {
  const navigate = useNavigate();
  const { user } = useAuth();

  const [movies, setMovies] = useState([]);
  const [genres, setGenres] = useState([]);
  const [query, setQuery] = useState("");
  const [people, setPeople] = useState([]);
  const [selectedGenre, setSelectedGenre] = useState("");
  const [searchMode, setSearchMode] = useState("movie");
  const [loading, setLoading] = useState(true);
  const [importingId, setImportingId] = useState(null);
  const [movieDetails, setMovieDetails] = useState(null);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [message, setMessage] = useState("");

  const loadPopularMovies = useCallback(async () => {
    try {
      setLoading(true);
      const response = await getPopularMovies();
      setMovies(response.data.results || []);
    } catch {
      setMessage("Unable to load popular movies.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getPopularMovies()
      .then((response) => {
        if (active) setMovies(response.data.results || []);
      })
      .catch(() => {
        if (active) setMessage("Unable to load popular movies.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    getGenres()
      .then((response) => {
        if (active) setGenres(response.data.genres || []);
      })
      .catch((error) => {
        console.error("Genre loading failed:", error);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSearch = async (e) => {
    e.preventDefault();

    if (!query.trim()) return;

    try {
      setLoading(true);
      setMessage("");

      if (searchMode === "movie") {
        const response = await searchMovies(query);
        setMovies(response.data.results || []);
        setPeople([]);
      } else {
        const response = await searchPeople(query);
        setPeople(response.data.results || []);
        setMovies([]);
      }
    } catch {
      setMessage("Search failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleGenreChange = async (genreId) => {
      console.log("Selected Genre ID:", genreId);
      console.log("Genre selection triggered");
    setSelectedGenre(genreId);
    setQuery("");
    setPeople([]);

    try {
      setLoading(true);

      if (!genreId) {
        await loadPopularMovies();
        return;
      }

      const response = await discoverMovies(genreId);
      setMovies(response.data.results || []);
    } catch {
      setMessage("Unable to discover movies.");
    } finally {
      setLoading(false);
    }
  };

  const handlePersonMovies = async (personId) => {
    try {
      setLoading(true);
      setPeople([]);

      const response = await getPersonMovies(personId);
      setMovies(response.data.cast || []);
    } catch {
      setMessage("Unable to load this person's movies.");
    } finally {
      setLoading(false);
    }
  };

  const handleViewDetails = async (movieId) => {
    setDetailsLoading(true);
    setMessage("");
    try {
      const response = await getMovieDetails(movieId);
      setMovieDetails(response.data);
    } catch (error) {
      setMessage(
        error.response?.data?.detail || "Unable to load movie details."
      );
    } finally {
      setDetailsLoading(false);
    }
  };

const handleCreateWatchSpace = async (movie) => {
  if (user?.role?.toLowerCase() !== "admin") {
    navigate("/watch-rooms", {
      state: {
        selectedTmdbId: movie.id,
        selectedMovieName: movie.title || movie.name,
        openCreateForm: true,
      },
    });
    return;
  }

  try {
    setImportingId(movie.id);
    setMessage("");

    const response = await importMovie(movie.id);

    navigate("/watch-rooms", {
      state: {
        selectedTitleId: response.data.title_id,
        selectedMovieName: response.data.name,
        openCreateForm: true,
      },
    });

  } catch (error) {
    setMessage(
      error.response?.data?.detail || "Movie import failed."
    );
  } finally {
    setImportingId(null);
  }
};


  return (
    <div className="movie-discovery-page">
      <header className="discovery-header">
        <div>
          <h1>Discover Movies</h1>
          <p>Explore movies, genres, actors and actresses.</p>
        </div>

        <button onClick={() => navigate("/watch-rooms")}>
          My Watch Rooms
        </button>
      </header>

      <form className="movie-search-form" onSubmit={handleSearch}>
        <select
          value={searchMode}
          onChange={(e) => {
            setSearchMode(e.target.value);
            setPeople([]);
          }}
        >
          <option value="movie">Movies</option>
          <option value="person">Actors / Actresses</option>
        </select>

        <input
          type="text"
          placeholder={
            searchMode === "movie"
              ? "Search for movies..."
              : "Search actors or actresses..."
          }
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />

        <button type="submit">Search</button>
      </form>

      <section className="genre-section">
        <label htmlFor="genre-filter">Explore by genre:</label>

        <select
          id="genre-filter"
          value={selectedGenre}
          onChange={(e) => handleGenreChange(e.target.value)}
        >
          <option value="">Popular Movies</option>

          {genres.map((genre) => (
            <option key={genre.id} value={genre.id}>
              {genre.name}
            </option>
          ))}
        </select>
      </section>

      {message && <p className="discovery-message">{message}</p>}

      {loading && <p className="loading-message">Loading...</p>}

      {!loading && people.length > 0 && (
        <section>
          <h2>People</h2>

          <div className="people-grid">
            {people.map((person) => (
              <button
                className="person-card"
                key={person.id}
                onClick={() => handlePersonMovies(person.id)}
              >
                {person.profile_path ? (
                  <img
                    src={`${IMAGE_BASE_URL}${person.profile_path}`}
                    alt={person.name}
                  />
                ) : (
                  <div className="no-image">No Image</div>
                )}

                <strong>{person.name}</strong>
                <span>
                  {person.known_for_department || "Artist"}
                </span>
                <small>View Movies</small>
              </button>
            ))}
          </div>
        </section>
      )}

      {!loading && movies.length > 0 && (
        <section className="movies-section">
          <h2>Movies</h2>

          <div className="movies-grid">
            {movies.map((movie) => (
              <article className="movie-card" key={movie.id}>
                {movie.poster_path ? (
                  <img
                    src={`${IMAGE_BASE_URL}${movie.poster_path}`}
                    alt={movie.title || movie.name}
                  />
                ) : (
                  <div className="no-image">No Poster</div>
                )}

                <div className="movie-card-content">
                  <h3>{movie.title || movie.name}</h3>

                  <p>
                    {movie.release_date?.slice(0, 4) ||
                      "Release date unavailable"}
                  </p>

                  <p>
                    ⭐ {movie.vote_average?.toFixed(1) || "N/A"}
                  </p>

                  <button
                    className="movie-details-button"
                    onClick={() => handleViewDetails(movie.id)}
                    disabled={detailsLoading}
                  >
                    {detailsLoading ? "Loading details..." : "View Details"}
                  </button>
                  <button
  onClick={() => handleCreateWatchSpace(movie)}
  disabled={importingId === movie.id}
>
  {importingId === movie.id
    ? "Preparing..."
    : "Create Watch Space"}
</button>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {!loading && movies.length === 0 && people.length === 0 && (
        <p className="empty-message">No results found.</p>
      )}

      {movieDetails && (
        <div className="movie-details-backdrop">
          <section
            className="movie-details-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="movie-details-title"
          >
            <button
              className="movie-details-close"
              onClick={() => setMovieDetails(null)}
              aria-label="Close movie details"
            >
              ×
            </button>
            {movieDetails.poster_path && (
              <img
                src={`${IMAGE_BASE_URL}${movieDetails.poster_path}`}
                alt={`${movieDetails.title} poster`}
              />
            )}
            <div>
              <h2 id="movie-details-title">{movieDetails.title}</h2>
              <p>{movieDetails.overview || "No overview available."}</p>
              <p>
                {movieDetails.release_date || "Release date unavailable"}
                {movieDetails.vote_average != null &&
                  ` · ★ ${Number(movieDetails.vote_average).toFixed(1)}`}
              </p>
              <button
                onClick={() => {
                  setMovieDetails(null);
                  handleCreateWatchSpace(movieDetails);
                }}
              >
                Create Watch Space
              </button>
            </div>
          </section>
        </div>
      )}

      <footer className="tmdb-credit">
        This product uses the TMDB API but is not endorsed or certified by TMDB.
      </footer>
    </div>
  );
}

export default MovieDiscovery;
