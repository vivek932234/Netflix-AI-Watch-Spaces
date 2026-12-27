import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api from "../services/api";

function TitleDetails() {
  const { titleId } = useParams();
  const navigate = useNavigate();
  const [title, setTitle] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.get(`/titles/${titleId}`)
      .then((response) => {
        if (active) setTitle(response.data);
      })
      .catch((requestError) => {
        if (active) {
          setError(
            requestError.response?.data?.detail || "Unable to load title details."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [titleId]);

  if (loading) {
    return <main className="title-details-page" role="status">Loading title...</main>;
  }
  if (error || !title) {
    return (
      <main className="title-details-page">
        <p className="room-error" role="alert">{error || "Title not found."}</p>
        <button onClick={() => navigate("/dashboard")}>Back to Dashboard</button>
      </main>
    );
  }

  return (
    <main className="title-details-page">
      <button onClick={() => navigate(-1)}>Back</button>
      <div className="title-details-content">
        {title.poster_path && (
          <img
            src={`https://image.tmdb.org/t/p/w500${title.poster_path}`}
            alt={`${title.name} poster`}
          />
        )}
        <div>
          <h1>{title.name}</h1>
          {title.genre && <p>{title.genre}</p>}
          {title.vote_average != null && (
            <p>★ {Number(title.vote_average).toFixed(1)} / 10</p>
          )}
          {title.release_date && <p>{title.release_date}</p>}
          <p>{title.description || "No overview is available for this title."}</p>
          <button
            onClick={() =>
              navigate("/watch-rooms", {
                state: {
                  selectedTitleId: title.id,
                  selectedMovieName: title.name,
                  openCreateForm: true,
                },
              })
            }
          >
            Create Watch Space
          </button>
        </div>
      </div>
    </main>
  );
}

export default TitleDetails;
