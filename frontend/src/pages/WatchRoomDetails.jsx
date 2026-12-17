
import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api from "../services/api";
import VideoPlayer from "../components/VideoPlayer";
import ChatPanel from "../components/ChatPanel";
import AIAssistant from "../components/AIAssistant";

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
  const [onlineParticipants, setOnlineParticipants] = useState([]);

  // AI Timeline Trivia
  const [activeTrivia, setActiveTrivia] = useState(null);
  const [triviaEnabled, setTriviaEnabled] = useState(true);
  const [currentPosition, setCurrentPosition] = useState(0);

  // Subtitle states
  const [subtitleLanguage, setSubtitleLanguage] = useState("en");
  const [selectedSubtitleTrackId, setSelectedSubtitleTrackId] = useState("");
  const [localizedSubtitles, setLocalizedSubtitles] = useState([]);
  const [availableSubtitleTracks, setAvailableSubtitleTracks] = useState([]);

  const lastTriviaIdRef = useRef(null);
  const socketRef = useRef(null);

  // Fetch Watch Space details
  const fetchRoomDetails = useCallback(async () => {
    try {
      const response = await api.get(`/watch-spaces/${roomId}`);

      console.log("Watch Room API Response:", response.data);
      console.log("Trailer URL:", response.data.trailer_url);
      console.log("Video Asset URL:", response.data.video_asset_url);
      console.log("Title ID:", response.data.title_id);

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

  // Fetch subtitle tracks and subtitle timeline events
const fetchLocalizedSubtitles = useCallback(async () => {
  if (!room?.title_id) return;

  try {
    // Fetch available subtitle tracks
    const tracksResponse = await api.get(
      `/titles/${room.title_id}/subtitle-tracks`
    );

    const activeTracks = (tracksResponse.data.tracks || []).filter(
      (track) => track.is_active
    );

    setAvailableSubtitleTracks(activeTracks);

    // Preserve selected track if it is still active
    const existingSelection = activeTracks.find(
      (track) => String(track.id) === String(selectedSubtitleTrackId)
    );

    const selectedTrack = existingSelection || activeTracks[0] || null;

    if (selectedTrack) {
      setSelectedSubtitleTrackId(String(selectedTrack.id));
      setSubtitleLanguage(selectedTrack.language);
    } else {
      setSelectedSubtitleTrackId("");
      setSubtitleLanguage("en");
    }

    // Fetch subtitle timeline events
    const response = await api.get(
      `/titles/${room.title_id}/timeline`,
      {
        params: {
          start_seconds: 0,
        },
      }
    );

    const subtitleEvents = response.data.filter(
      (event) => event.event_type === "subtitle"
    );

    setLocalizedSubtitles(subtitleEvents);
  } catch (err) {
    console.error("Unable to load subtitle tracks:", err);
  }
}, [room?.title_id, selectedSubtitleTrackId]);

  useEffect(() => {
    fetchLocalizedSubtitles();
  }, [fetchLocalizedSubtitles]);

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

  // Connect to Watch Space WebSocket with automatic reconnection
  useEffect(() => {
    if (!room || room.status === "ended") {
      setWsStatus("Room is not active");
      setOnlineParticipants([]);
      return;
    }

    const token = localStorage.getItem("access_token");

    if (!token) {
      setWsStatus("Authentication token not found");
      return;
    }

    let isActive = true;
    let socket = null;
    let reconnectTimer = null;
    let reconnectAttempts = 0;

    const connectWebSocket = () => {
      if (!isActive) return;

      setWsStatus(
        reconnectAttempts === 0
          ? "Connecting..."
          : "Reconnecting..."
      );

      socket = new WebSocket(
        `ws://127.0.0.1:8000/ws/watch-spaces/${roomId}?token=${encodeURIComponent(token)}`
      );

      socketRef.current = socket;

      socket.onopen = () => {
        if (!isActive) return;

        reconnectAttempts = 0;
        setWsStatus("Connected to Watch Space");

        console.log("WebSocket connected");
      };

      socket.onmessage = (event) => {
        if (!isActive) return;

        const data = JSON.parse(event.data);

        console.log("WebSocket message:", data);

        if (data.type === "connection") {
          setWsStatus("Connected to Watch Space");
          setOnlineParticipants(data.online_participants || []);

          if (typeof data.trivia_enabled === "boolean") {
            setTriviaEnabled(data.trivia_enabled);
          }
        }

        if (data.type === "trivia_toggle") {
          setTriviaEnabled(data.enabled);

          if (!data.enabled) {
            setActiveTrivia(null);
            lastTriviaIdRef.current = null;
          }

          console.log("AI Trivia setting updated:", data.enabled);
        }

        if (data.type === "user_joined") {
          setOnlineParticipants(data.online_participants || []);
          console.log(`${data.user.username} joined the room`);
        }

        if (data.type === "user_left") {
          setOnlineParticipants(data.online_participants || []);
          console.log(`${data.user.username} left the room`);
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

        // Receive playback commands from other participants
        if (
          ["play", "pause", "seek", "sync"].includes(data.type) &&
          Number(data.user_id) !== Number(currentUser?.id)
        ) {
          setPlaybackCommand({
            type: data.type,
            position: Number(data.position) || 0,
            status: data.status,
            receivedAt: Date.now(),
          });
        }
      };

      socket.onerror = () => {
        if (isActive) {
          setWsStatus("Connection error");
        }
      };

      socket.onclose = () => {
        if (socketRef.current === socket) {
          socketRef.current = null;
        }

        if (!isActive) return;

        reconnectAttempts += 1;

        if (reconnectAttempts > 5) {
          setWsStatus(
            "Reconnection failed. Please refresh the page."
          );
          return;
        }

        const delay = Math.min(
          1000 * Math.pow(2, reconnectAttempts - 1),
          10000
        );

        setWsStatus(
          `Disconnected. Reconnecting (${reconnectAttempts}/5)...`
        );

        console.log(`Reconnecting in ${delay / 1000} seconds`);

        reconnectTimer = window.setTimeout(
          connectWebSocket,
          delay
        );
      };
    };

    connectWebSocket();

    return () => {
      isActive = false;

      if (reconnectTimer) {
        window.clearTimeout(reconnectTimer);
      }

      if (socket) {
        socket.close();
      }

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

  // Fetch trivia based on current playback position
  const checkTrivia = useCallback(
    async (position) => {
      if (!triviaEnabled || !room?.title_id) {
        return;
      }

      console.log("TRIVIA CHECK:", {
        position,
        titleId: room.title_id,
        triviaEnabled,
      });

      try {
        const response = await api.get(
          `/titles/${room.title_id}/trivia`,
          {
            params: {
              current_seconds: Math.floor(position),
            },
          }
        );

        const trivia = response.data;

        console.log("TRIVIA API RESULT:", trivia);

        // No trivia available at this timestamp
        if (!trivia.id) {
          setActiveTrivia(null);
          lastTriviaIdRef.current = null;
          return;
        }

        // Display trivia for 10 seconds after its marker
        if (
          position < trivia.ts_seconds ||
          position - trivia.ts_seconds > 10
        ) {
          setActiveTrivia(null);
          lastTriviaIdRef.current = null;
          return;
        }

        // Avoid displaying the same trivia repeatedly
        if (lastTriviaIdRef.current !== trivia.id) {
          lastTriviaIdRef.current = trivia.id;
          setActiveTrivia(trivia);

          console.log(
            "DISPLAYING TRIVIA:",
            trivia.payload?.text
          );
        }
      } catch (err) {
        console.error(
          "Unable to fetch timeline trivia:",
          err
        );
      }
    },
    [room?.title_id, triviaEnabled]
  );

  // Check trivia whenever synchronized playback position changes
  useEffect(() => {
    if (!playbackCommand) return;

    if (
      ["play", "pause", "seek", "sync"].includes(
        playbackCommand.type
      )
    ) {
      checkTrivia(playbackCommand.position);
    }
  }, [playbackCommand, checkTrivia]);

  // Hide the current card when trivia is disabled
  useEffect(() => {
    if (!triviaEnabled) {
      setActiveTrivia(null);
      lastTriviaIdRef.current = null;
    }
  }, [triviaEnabled]);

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
        message,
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
        err.response?.data?.detail ||
          "Failed to start Watch Space."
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
        err.response?.data?.detail ||
          "Failed to end Watch Space."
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
    } catch (err) {
      console.error("Failed to copy invite code:", err);
      alert("Unable to copy invite code.");
    }
  };

  // Loading state
  if (loading) {
    return (
      <div className="room-loading">
        Loading Watch Space...
      </div>
    );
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

        {/* Online Participants */}
        <div className="online-participants">
          <h3>
            Online Participants ({onlineParticipants.length})
          </h3>

          {onlineParticipants.length === 0 ? (
            <p>No participants online.</p>
          ) : (
            <div className="online-participants-list">
              {onlineParticipants.map((participant) => (
                <div
                  key={participant.user_id}
                  className="online-participant"
                >
                  <span className="online-indicator"></span>

                  <span>{participant.username}</span>

                  {Number(participant.user_id) ===
                    Number(room.host_user_id) && (
                    <strong>Host</strong>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {error && <div className="room-error">{error}</div>}

        {success && (
          <div className="room-success">{success}</div>
        )}

        {/* Host Room Controls */}
        {isHost && (
          <div className="room-lifecycle-controls">
            {room.status === "scheduled" && (
              <button
                className="create-room-btn"
                onClick={startRoom}
                disabled={actionLoading}
              >
                {actionLoading
                  ? "Starting..."
                  : "▶ Start Room"}
              </button>
            )}

            {room.status === "live" && (
              <button
                className="end-room-btn"
                onClick={endRoom}
                disabled={actionLoading}
              >
                {actionLoading
                  ? "Ending..."
                  : "■ End Room"}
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
            <strong>
              {room.title_name || "Unknown Movie"}
            </strong>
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
        {(room.trailer_url || room.video_asset_url) && (
          <div className="room-video-section">
            <h2>Now Watching: {room.title_name}</h2>

            {/* Dynamic Subtitle Language Dropdown */}
            <div className="subtitle-language-control">
  <label htmlFor="subtitle-language">
    Subtitle Track:
  </label>

  <select
    id="subtitle-language"
    value={selectedSubtitleTrackId}
    onChange={(e) => {
      const selectedTrack = availableSubtitleTracks.find(
        (track) => String(track.id) === e.target.value
      );

      setSelectedSubtitleTrackId(e.target.value);

      if (selectedTrack) {
        setSubtitleLanguage(selectedTrack.language);
      }
    }}
  >
    {availableSubtitleTracks.map((track) => (
      <option key={track.id} value={String(track.id)}>
        {track.language_name} — {track.track_id} (v{track.version})
      </option>
    ))}
  </select>
</div>

            {room.poster_path && (
              <img
                src={`https://image.tmdb.org/t/p/w500${room.poster_path}`}
                alt={room.title_name}
                className="room-movie-poster"
              />
            )}

            {/* AI Trivia Toggle */}
            <div className="trivia-toggle">
              <label>
                <input
                  type="checkbox"
                  checked={triviaEnabled}
                  disabled={!isHost}
                  onChange={(e) => {
                    const socket = socketRef.current;

                    if (
                      !socket ||
                      socket.readyState !== WebSocket.OPEN
                    ) {
                      console.warn("WebSocket is not connected.");
                      return;
                    }

                    socket.send(
                      JSON.stringify({
                        type: "trivia_toggle",
                        enabled: e.target.checked,
                      })
                    );
                  }}
                />
                Enable AI Movie Trivia
              </label>
            </div>

            <VideoPlayer
              videoUrl={
                room.trailer_url || room.video_asset_url
              }
              isHost={isHost}
              playbackCommand={playbackCommand}
              subtitleLanguage={subtitleLanguage}
              selectedSubtitleTrack={availableSubtitleTracks.find(
  (track) => String(track.id) === String(selectedSubtitleTrackId)
) || null}
              localizedSubtitles={localizedSubtitles}
              currentPosition={currentPosition}
              onPlay={(position) =>
                sendPlaybackEvent("play", position)
              }
              onPause={(position) =>
                sendPlaybackEvent("pause", position)
              }
              onSeek={(position) =>
                sendPlaybackEvent("seek", position)
              }
              onPosition={(position) => {
                setCurrentPosition(position);

                if (isHost) {
                  sendPlaybackEvent("position", position);
                }

                checkTrivia(position);
              }}
            />

            {/* AI Timeline Trivia Card */}
            {triviaEnabled && activeTrivia && (
              <div className="trivia-card">
                <div className="trivia-card-header">
                  <span>🧠 AI Movie Trivia</span>
                  <span>Interesting Fact</span>
                </div>

                <p>{activeTrivia.payload?.text}</p>
              </div>
            )}
          </div>
        )}

        {/* Real-time Chat */}
        <ChatPanel
          messages={chatMessages}
          onSendMessage={sendChatMessage}
          currentUser={currentUser}
        />

        <AIAssistant
          roomId={roomId}
          currentPosition={currentPosition}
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
