
import { useAuth } from "../context/authContextValue";
import { useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import api from "../services/api";

const Dashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [recommendations, setRecommendations] = useState([]);
  const [watchHistory, setWatchHistory] = useState([]);
  const [watchRooms, setWatchRooms] = useState([]);
  const [activityError, setActivityError] = useState("");
  const [dashboardError, setDashboardError] = useState("");
  const [recommendationsLoading, setRecommendationsLoading] = useState(true);
  const [activityLoading, setActivityLoading] = useState(true);
  const [analyticsByRoom, setAnalyticsByRoom] = useState({});
  const [analyticsLoadingRoom, setAnalyticsLoadingRoom] = useState(null);

  useEffect(() => {
    api.get("/recommendations/")
      .then((response) => setRecommendations(response.data.recommendations || []))
      .catch((error) => setDashboardError(
        error.response?.data?.detail || "Unable to load recommendations."
      ))
      .finally(() => setRecommendationsLoading(false));

    Promise.all([
      api.get("/recommendations/history"),
      api.get("/watch-spaces/my-rooms"),
    ])
      .then(([historyResponse, roomsResponse]) => {
        setWatchHistory(historyResponse.data.history || []);
        setWatchRooms(roomsResponse.data.rooms || []);
      })
      .catch((error) => setActivityError(
        error.response?.data?.detail || "Unable to load your watch activity."
      ))
      .finally(() => setActivityLoading(false));
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const openRoom = async (room) => {
    if (!room.is_member) {
      try {
        await api.post("/watch-spaces/join", {
          invite_code: room.invite_code,
        });
      } catch (error) {
        setActivityError(
          error.response?.data?.detail || "Unable to rejoin this Watch Space."
        );
        return;
      }
    }

    navigate(`/watch-rooms/${room.id}`);
  };

  const loadRoomAnalytics = async (roomId) => {
    setAnalyticsLoadingRoom(roomId);
    setActivityError("");
    try {
      const response = await api.get(`/watch-spaces/${roomId}/analytics`);
      setAnalyticsByRoom((previous) => ({
        ...previous,
        [roomId]: response.data,
      }));
    } catch (error) {
      setActivityError(
        error.response?.data?.detail || "Unable to load session analytics."
      );
    } finally {
      setAnalyticsLoadingRoom(null);
    }
  };

  return (
    <div className="dashboard-container">
      <nav className="dashboard-navbar">
        <h2>NETFLIX AI</h2>

        <div>
          <button onClick={() => navigate("/movies")}>
            Discover Movies
          </button>
          {user?.role?.toLowerCase() === "admin" && (
            <button onClick={() => navigate("/admin/timeline")}>
              Admin Timeline
            </button>
          )}

          <button onClick={handleLogout}>
            Logout
          </button>
        </div>
      </nav>

      <main className="dashboard-content">
        <h1>
          Welcome, {user?.username || "User"}!
        </h1>

        <p>
          Welcome to Netflix AI Watch Spaces.
        </p>

        <div className="dashboard-cards">
          <div className="dashboard-card">
            <h3>Discover Movies</h3>
            <p>
              Explore popular movies, search by genre,
              and discover films featuring your favourite actors.
            </p>
            <button onClick={() => navigate("/movies")}>
              Explore Movies
            </button>
          </div>
          <div className="dashboard-card">
            <h3>Watch Rooms</h3>
            <p>Create or join rooms with friends.</p>
            <button onClick={() => navigate("/watch-rooms")}>
              Create or Join
            </button>
          </div>
          {user?.role?.toLowerCase() === "admin" && <div className="dashboard-card">
            <h3>Content Management</h3>
            <p>Upload and validate title timeline metadata.</p>
            <button onClick={() => navigate("/admin/timeline")}>
              Manage Timelines
            </button>
          </div>}
        </div>

        <section className="dashboard-activity">
          <h2>Your Watch Activity</h2>
          {activityError && (
            <p className="room-error" role="alert">{activityError}</p>
          )}
          {activityLoading ? (
            <p role="status">Loading your watch activity...</p>
          ) : (
            <>
              <div className="dashboard-activity-section">
                <h3>Recently Watched</h3>
                {watchHistory.length === 0 ? (
                  <p>No watch history yet. Start a Watch Space to build your history.</p>
                ) : (
                  <div className="dashboard-history-grid">
                    {watchHistory.map((item) => (
                      <article className="dashboard-history-card" key={item.title_id}>
                        {item.poster_path ? (
                          <img
                            src={`https://image.tmdb.org/t/p/w500${item.poster_path}`}
                            alt={`${item.name} poster`}
                            loading="lazy"
                          />
                        ) : (
                          <div className="dashboard-history-poster">No poster</div>
                        )}
                        <div>
                          <h4>{item.name}</h4>
                          <p>{item.genre || "Genre not listed"}</p>
                          <p>{item.completed ? "Completed" : `${item.watched_seconds} seconds watched`}</p>
                          <button onClick={() => navigate(`/titles/${item.title_id}`)}>
                            View Details
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </div>

              <div className="dashboard-activity-section">
                <h3>Upcoming, Active, and Past Watch Spaces</h3>
                {watchRooms.length === 0 ? (
                  <p>No Watch Spaces yet. Create one or join with an invite code.</p>
                ) : (
                  <div className="dashboard-room-grid">
                    {watchRooms.slice(0, 9).map((room) => (
                      <article className="dashboard-room-card" key={room.id}>
                        <span className="room-status">{room.status}</span>
                        <h4>{room.room_name}</h4>
                        <p>{room.title_name || "Title not selected"}</p>
                        <p>
                          {room.participant_count} / {room.max_participants} participants
                        </p>
                        {room.status === "ended" ? (
                          <>
                            <button
                              onClick={() => loadRoomAnalytics(room.id)}
                              disabled={analyticsLoadingRoom === room.id}
                            >
                              {analyticsLoadingRoom === room.id
                                ? "Loading analytics..."
                                : "View Session Analytics"}
                            </button>
                            {analyticsByRoom[room.id] && (
                              <dl className="dashboard-analytics">
                                <div><dt>Duration</dt><dd>{analyticsByRoom[room.id].duration_seconds}s</dd></div>
                                <div><dt>Peak participants</dt><dd>{analyticsByRoom[room.id].peak_concurrent_participants}</dd></div>
                                <div><dt>AI questions</dt><dd>{analyticsByRoom[room.id].ai_questions_asked}</dd></div>
                                <div><dt>Trivia cards</dt><dd>{analyticsByRoom[room.id].trivia_cards_surfaced}</dd></div>
                                <div><dt>Chat messages</dt><dd>{analyticsByRoom[room.id].chat_activity_volume}</dd></div>
                              </dl>
                            )}
                          </>
                        ) : (
                          <button onClick={() => openRoom(room)}>
                            {room.status === "live" ? "Quick Rejoin" : "Open Watch Space"}
                          </button>
                        )}
                      </article>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </section>

        <section className="recommendation-section">
          <div className="recommendation-heading">
            <div>
              <h2>AI Recommendations</h2>
              <p>Ranked from your activity, genres, and popular titles.</p>
            </div>
          </div>
          {recommendationsLoading ? (
            <p role="status">Loading recommendations...</p>
          ) : dashboardError ? (
            <p className="room-error" role="alert">{dashboardError}</p>
          ) : recommendations.length === 0 ? (
            <div className="recommendation-empty">
              <p>No titles are available yet. Discover or import a title to get started.</p>
              <button onClick={() => navigate("/movies")}>Discover Titles</button>
            </div>
          ) : (
            <div className="recommendation-grid">
              {recommendations.map((title) => (
                <article key={title.id} className="recommendation-card">
                  {title.poster_path ? (
                    <img
                      src={`https://image.tmdb.org/t/p/w500${title.poster_path}`}
                      alt={`${title.name} poster`}
                      loading="lazy"
                    />
                  ) : (
                    <div className="recommendation-poster-placeholder">
                      No poster
                    </div>
                  )}
                  <div className="recommendation-card-body">
                    <h3>{title.name}</h3>
                    <p className="recommendation-meta">
                      {title.genre || "Genre not listed"}
                      {title.vote_average != null &&
                        ` · ★ ${Number(title.vote_average).toFixed(1)}`}
                    </p>
                    {title.description && (
                      <p className="recommendation-overview">
                        {title.description}
                      </p>
                    )}
                    <small>{title.reason}</small>
                    <div className="recommendation-actions">
                      <button
                        onClick={() => navigate(`/titles/${title.id}`)}
                      >
                        View Details
                      </button>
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
                        Watch Together
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="social-watch-callout">
          <div>
            <h2>Social Watch</h2>
            <p>Create a room, invite friends with a code, and watch in sync.</p>
          </div>
          <button onClick={() => navigate("/watch-rooms")}>
            Open Watch Spaces
          </button>
        </section>
      </main>
    </div>
  );
};

export default Dashboard;
