
import { useCallback, useState, useEffect } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import api from "../services/api";

function WatchRooms() {
  const navigate = useNavigate();

  const location = useLocation();

const incomingTitleId = location.state?.selectedTitleId;
const incomingMovieName = location.state?.selectedMovieName;
const incomingTmdbId = location.state?.selectedTmdbId;

  const [showCreateForm, setShowCreateForm] = useState(
    () => Boolean(location.state?.openCreateForm)
  );
  const [roomName, setRoomName] = useState(
    () => location.state?.selectedMovieName
      ? `${location.state.selectedMovieName} Watch Party`
      : ""
  );
  const [maxParticipants, setMaxParticipants] = useState(5);
  const [selectedTitleId, setSelectedTitleId] = useState(() =>
    incomingTmdbId
      ? `tmdb:${incomingTmdbId}`
      : String(incomingTitleId || "")
  );
  const [tmdbSelection, setTmdbSelection] = useState(() =>
    incomingTmdbId
      ? { id: incomingTmdbId, name: incomingMovieName }
      : null
  );
  const [titles, setTitles] = useState([]);
  const [titlesLoading, setTitlesLoading] = useState(true);

  const [inviteCode, setInviteCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [myRooms, setMyRooms] = useState([]);
  const [roomsLoading, setRoomsLoading] = useState(true);

  const fetchMyRooms = useCallback(async () => {
    try {
      const response = await api.get("/watch-spaces/my-rooms");
      setMyRooms(response.data.rooms);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load your Watch Rooms."
      );
    } finally {
      setRoomsLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api.get("/titles/")
      .then((response) => {
        if (active) setTitles(response.data);
      })
      .catch((err) => {
        if (active) {
          setError(
            err.response?.data?.detail || "Unable to load movies."
          );
        }
      })
      .finally(() => {
        if (active) setTitlesLoading(false);
      });

    api.get("/watch-spaces/my-rooms")
      .then((response) => {
        if (active) setMyRooms(response.data.rooms || []);
      })
      .catch((err) => {
        if (active) {
          setError(
            err.response?.data?.detail || "Unable to load your Watch Rooms."
          );
        }
      })
      .finally(() => {
        if (active) setRoomsLoading(false);
      });

    if (location.state?.openCreateForm) {
      navigate(location.pathname, {
        replace: true,
        state: null,
      });
    }
    return () => {
      active = false;
    };
  }, [location.pathname, location.state?.openCreateForm, navigate]);

  const createRoom = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      const roomPayload = {
        room_name: roomName,
        max_participants: Number(maxParticipants),
        is_private: true,
        ai_verbosity: "normal",
        voting_enabled: true,
      };
      const response = selectedTitleId.startsWith("tmdb:")
        ? await api.post("/watch-spaces/from-tmdb", {
            ...roomPayload,
            tmdb_id: Number(selectedTitleId.slice("tmdb:".length)),
          })
        : await api.post("/watch-spaces/", {
            ...roomPayload,
            title_id: Number(selectedTitleId),
          });

      setSuccess(
        `Room created! Invite code: ${response.data.invite_code}`
      );

      setRoomName("");
      setMaxParticipants(5);
      setSelectedTitleId("");
      setTmdbSelection(null);
      setShowCreateForm(false);

      await fetchMyRooms();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to create Watch Space."
      );
    } finally {
      setLoading(false);
    }
  };

  const joinRoom = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      const response = await api.post("/watch-spaces/join", {
        invite_code: inviteCode.trim().toUpperCase(),
      });

      setSuccess(response.data.message);
      setInviteCode("");

      await fetchMyRooms();

      setTimeout(() => {
        navigate(`/watch-rooms/${response.data.watch_space_id}`);
      }, 800);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to join Watch Space."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="watch-rooms-page">
      <div className="watch-rooms-header">
        <div>
          <button
            className="back-btn"
            onClick={() => navigate("/dashboard")}
          >
            ← Back to Dashboard
          </button>

          <h1>Watch Spaces</h1>
          <p>Create a private watch party or join your friends.</p>
        </div>

        <button
          className="create-room-btn"
          onClick={() => setShowCreateForm(!showCreateForm)}
        >
          {showCreateForm ? "Close Form" : "+ Create Watch Space"}
        </button>
      </div>

      {error && <div className="room-error">{error}</div>}
      {success && <div className="room-success">{success}</div>}

      {showCreateForm && (
        <form className="room-form" onSubmit={createRoom}>
          <h2>Create a Watch Space</h2>

          <label>Room Name</label>
          <input
            type="text"
            value={roomName}
            onChange={(e) => setRoomName(e.target.value)}
            placeholder="Enter room name"
            minLength={3}
            maxLength={255}
            required
          />

          <label>Select Movie</label>
          <select
            value={selectedTitleId}
            onChange={(e) => setSelectedTitleId(e.target.value)}
            required
            disabled={titlesLoading || titles.length === 0}
          >
            <option value="">
              {titlesLoading ? "Loading movies..." : "Choose a movie"}
            </option>
            {tmdbSelection && (
              <option value={`tmdb:${tmdbSelection.id}`}>
                {tmdbSelection.name} (TMDB)
              </option>
            )}

            {titles.map((title) => (
              <option key={title.id} value={title.id}>
                {title.name} ({title.genre || "Uncategorized"})
              </option>
            ))}
          </select>

          {!titlesLoading && titles.length === 0 && (
            <p>No movies available. Please add movies to the catalog.</p>
          )}

          <label>Maximum Participants</label>
          <input
            type="number"
            value={maxParticipants}
            onChange={(e) => setMaxParticipants(e.target.value)}
            min="2"
            max="50"
            required
          />

          <button
            type="submit"
            disabled={loading || titlesLoading || titles.length === 0}
          >
            {loading ? "Creating..." : "Create Room"}
          </button>
        </form>
      )}

      <div className="my-watch-rooms">
        <h2>My Watch Rooms</h2>
        <p>Continue watching in rooms you created or joined.</p>

        {roomsLoading ? (
          <p>Loading your Watch Rooms...</p>
        ) : myRooms.length === 0 ? (
          <p>You haven't joined any Watch Rooms yet.</p>
        ) : (
          <div className="my-rooms-grid">
            {myRooms.map((room) => (
              <div className="my-room-card" key={room.id}>
                <span className="room-status">{room.status}</span>

                <h3>{room.room_name}</h3>

                <p>
                  Movie: {room.title_name || "Unknown Movie"}
                </p>

                <p>
                  Participants: {room.participant_count} / {room.max_participants}
                </p>

                <p>
                  Invite Code: <strong>{room.invite_code}</strong>
                </p>

                <button
                  onClick={() => navigate(`/watch-rooms/${room.id}`)}
                >
                  Open Room →
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="join-room-section">
        <h2>Join a Watch Space</h2>
        <p>Have an invitation code? Enter it below.</p>

        <form className="join-room-form" onSubmit={joinRoom}>
          <input
            type="text"
            value={inviteCode}
            onChange={(e) => setInviteCode(e.target.value)}
            placeholder="Enter invite code (NX-XXXXXX)"
            maxLength={20}
            required
          />

          <button type="submit" disabled={loading}>
            {loading ? "Please wait..." : "Join Room"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default WatchRooms;
