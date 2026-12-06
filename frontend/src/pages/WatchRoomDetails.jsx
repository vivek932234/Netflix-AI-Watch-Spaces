
import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api from "../services/api";
import VideoPlayer from "../components/VideoPlayer";
import ChatPanel from "../components/ChatPanel";

function WatchRoomDetails() {
  const { roomId } = useParams();
  const navigate = useNavigate();

  const [room, setRoom] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [wsStatus, setWsStatus] = useState("Connecting...");

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [playbackCommand, setPlaybackCommand] = useState(null);
  const [chatMessages, setChatMessages] = useState([]);

  const socketRef = useRef(null);

  // Fetch Watch Space details
  const fetchRoomDetails = useCallback(async () => {
    try {
      const response = await api.get(`/watch-spaces/${roomId}`);
      setRoom(response.data);
      setError("");
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load Watch Space."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [roomId]);

  // Fetch logged-in user
  const fetchCurrentUser = async () => {
    try {
      const response = await api.get("/auth/me");
      setCurrentUser(response.data);
    } catch (err) {
      console.error("Unable to fetch current user:", err);
    }
  };

  // Fetch previous chat messages
const fetchChatMessages = async () => {
  try {
    const response = await api.get(
      `/watch-spaces/${roomId}/messages`
    );

    setChatMessages(response.data);
  } catch (err) {
    console.error("Unable to load chat history:", err);
  }
};

  // Load room and user details
  useEffect(() => {
    fetchRoomDetails();
    fetchCurrentUser();
    fetchChatMessages();
  }, [fetchRoomDetails]);

  // Connect to the Watch Space WebSocket
  useEffect(() => {
    if (!room || room.status === "ended") {
      setWsStatus("Room is not active");
      return;
    }

    const token = localStorage.getItem("access_token");

    if (!token) {
      setWsStatus("Authentication token not found");
      return;
    }

    const socket = new WebSocket(
      `ws://127.0.0.1:8000/ws/watch-spaces/${roomId}?token=${encodeURIComponent(token)}`
    );

    socketRef.current = socket;

    socket.onopen = () => {
      setWsStatus("Connected");
      console.log("WebSocket connected");
    };

    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);

      console.log("WebSocket message:", data);

      if (data.type === "connection") {
        setWsStatus("Connected to Watch Space");
      }

      if (data.type === "chat") {
  setChatMessages((previousMessages) => {
    const alreadyExists = previousMessages.some(
      (msg) => msg.id === data.id
    );

    if (alreadyExists) {
      return previousMessages;
    }

    return [...previousMessages, data];
  });
}

      if (
        ["play", "pause", "seek"].includes(data.type) &&
        Number(data.user_id) !== Number(currentUser?.id)
      ) {
        setPlaybackCommand({
          type: data.type,
          position: Number(data.position) || 0,
          receivedAt: Date.now(),
        });
      }
    };

    socket.onerror = () => {
      setWsStatus("Connection error");
    };

    socket.onclose = () => {
      setWsStatus("Disconnected");
    };

    return () => {
      socket.close();

      if (socketRef.current === socket) {
        socketRef.current = null;
      }
    };
  }, [room, roomId, currentUser?.id]);

  // Check whether logged-in user is the host
  const isHost =
    currentUser !== null &&
    Number(currentUser.id) === Number(room?.host_user_id);

  // Send playback events through WebSocket
  const sendPlaybackEvent = (type, position) => {
    const socket = socketRef.current;

    if (!isHost || room?.status !== "live") {
      return;
    }

    if (!socket || socket.readyState !== WebSocket.OPEN) {
      console.warn("WebSocket is not connected.");
      return;
    }

    socket.send(
      JSON.stringify({
        type,
        position,
      })
    );

    console.log("Playback event sent:", type, position);
  };

  // Send chat message through existing WebSocket
const sendChatMessage = (message) => {
  const socket = socketRef.current;

  if (!socket || socket.readyState !== WebSocket.OPEN) {
    console.warn("WebSocket is not connected.");
    return;
  }

  socket.send(
    JSON.stringify({
      type: "chat",
      message: message,
    })
  );
};

  // Refresh room details
  const refreshParticipants = async () => {
    setRefreshing(true);
    await fetchRoomDetails();
  };

  // Start Watch Space
  const startRoom = async () => {
    setError("");
    setSuccess("");
    setActionLoading(true);

    try {
      const response = await api.post(
        `/watch-spaces/${roomId}/start`
      );

      setSuccess(response.data.message);
      await fetchRoomDetails();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to start Watch Space."
      );
    } finally {
      setActionLoading(false);
    }
  };

  // End Watch Space
  const endRoom = async () => {
    const confirmed = window.confirm(
      "Are you sure you want to end this Watch Space?"
    );

    if (!confirmed) return;

    setError("");
    setSuccess("");
    setActionLoading(true);

    try {
      const response = await api.post(
        `/watch-spaces/${roomId}/end`
      );

      setSuccess(response.data.message);
      await fetchRoomDetails();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to end Watch Space."
      );
    } finally {
      setActionLoading(false);
    }
  };

  // Copy invite code
  const copyInviteCode = async () => {
    try {
      await navigator.clipboard.writeText(room.invite_code);
      alert("Invite code copied successfully!");
    } catch (error) {
      console.error("Failed to copy invite code:", error);
      alert("Unable to copy invite code.");
    }
  };

  // Loading state
  if (loading) {
    return <div className="room-loading">Loading Watch Space...</div>;
  }

  // Error state
  if (error && !room) {
    return (
      <div className="room-error">
        <p>{error}</p>

        <button onClick={() => navigate("/watch-rooms")}>
          Back to Watch Spaces
        </button>
      </div>
    );
  }

  if (!room) return null;

  return (
    <div className="watch-room-details">

      <button
        className="back-btn"
        onClick={() => navigate("/watch-rooms")}
      >
        ← Back to Watch Spaces
      </button>

      <div className="room-details-card">

        <span className="room-status">
          {room.status}
        </span>

        <h1>{room.room_name}</h1>

        {/* WebSocket Status */}
        <div className="websocket-status">
          <strong>Real-time connection:</strong> {wsStatus}
        </div>

        {error && <div className="room-error">{error}</div>}
        {success && <div className="room-success">{success}</div>}

        {/* Host Room Controls */}
        {isHost && (
          <div className="room-lifecycle-controls">

            {room.status === "scheduled" && (
              <button
                className="create-room-btn"
                onClick={startRoom}
                disabled={actionLoading}
              >
                {actionLoading ? "Starting..." : "▶ Start Room"}
              </button>
            )}

            {room.status === "live" && (
              <button
                className="end-room-btn"
                onClick={endRoom}
                disabled={actionLoading}
              >
                {actionLoading ? "Ending..." : "■ End Room"}
              </button>
            )}

            {room.status === "ended" && (
              <p>This Watch Space has ended.</p>
            )}

          </div>
        )}

        {/* Invite Code */}
        <div className="room-invite">
          <span>
            Invite Code: <strong>{room.invite_code}</strong>
          </span>

          <button
            className="copy-invite-btn"
            onClick={copyInviteCode}
          >
            Copy Code
          </button>
        </div>

        {/* Refresh Participants */}
        <div className="room-refresh-section">
          <button
            className="refresh-room-btn"
            onClick={refreshParticipants}
            disabled={refreshing}
          >
            {refreshing
              ? "Refreshing..."
              : "↻ Refresh Participants"}
          </button>
        </div>

        {/* Room Information */}
        <div className="room-information">

          <div>
            <span>Room ID</span>
            <strong>{room.id}</strong>
          </div>

          <div>
            <span>Movie</span>
            <strong>{room.title_name || "Unknown Movie"}</strong>
          </div>

          <div>
            <span>Host User ID</span>
            <strong>{room.host_user_id}</strong>
          </div>

          <div>
            <span>Participants</span>
            <strong>
              {room.participant_count} / {room.max_participants}
            </strong>
          </div>

        </div>

        {/* Movie Video Player */}
        {room.video_asset_url && (
          <div className="room-video-section">

            <h2>Now Watching: {room.title_name}</h2>

            <VideoPlayer
              videoUrl={room.video_asset_url}
              isHost={isHost}
              playbackCommand={playbackCommand}
              onPlay={(position) =>
                sendPlaybackEvent("play", position)
              }
              onPause={(position) =>
                sendPlaybackEvent("pause", position)
              }
              onSeek={(position) =>
                sendPlaybackEvent("seek", position)
              }
            />

          </div>
        )}

        {/* Real-time Chat */}
<ChatPanel
  messages={chatMessages}
  onSendMessage={sendChatMessage}
  currentUser={currentUser}
/>

        {/* Room Settings */}
        <div className="room-features">

          <p>
            <strong>Privacy:</strong>{" "}
            {room.is_private ? "Private" : "Public"}
          </p>

          <p>
            <strong>AI Verbosity:</strong>{" "}
            {room.ai_verbosity}
          </p>

          <p>
            <strong>Voting:</strong>{" "}
            {room.voting_enabled ? "Enabled" : "Disabled"}
          </p>

        </div>

      </div>
    </div>
  );
}

export default WatchRoomDetails;
