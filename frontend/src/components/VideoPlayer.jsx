
import { useRef, useEffect } from "react";
import YouTube from "react-youtube";

function VideoPlayer({
  videoUrl,
  isHost,
  subtitleLanguage = "en",
  selectedSubtitleTrack = null,
  localizedSubtitles = [],
  currentPosition = 0,
  onPlay = () => {},
  onPause = () => {},
  onSeek = () => {},
  onPosition = () => {},
  playbackCommand,
}) {
  const videoRef = useRef(null);
  const youtubePlayerRef = useRef(null);

  const isApplyingRemoteCommand = useRef(false);
  const remoteCommandTimeout = useRef(null);
  const playbackRateTimeout = useRef(null);

  const lastObservedTime = useRef(null);
  const lastObservedAt = useRef(null);
  const lastObservedState = useRef(null);

  // Identify YouTube videos
  const isYouTube =
    videoUrl?.includes("youtube.com/embed/") ||
    videoUrl?.includes("youtu.be/");

  const getYouTubeId = (url) => {
    if (!url) return null;

    const match = url.match(
      /(?:youtube\.com\/embed\/|youtu\.be\/)([^?&/]+)/
    );

    return match ? match[1] : null;
  };

  const youtubeId = isYouTube ? getYouTubeId(videoUrl) : null;

// Filter subtitle events for the exact selected track
const selectedSubtitleEvents = selectedSubtitleTrack
  ? localizedSubtitles.filter((event) => {
      const payload = event.payload || {};

      return (
        event.event_type === "subtitle" &&
        payload.source_type === "subtitle_track" &&
        Number(payload.track_record_id) ===
          Number(selectedSubtitleTrack.id) &&
        payload.track_id === selectedSubtitleTrack.track_id &&
        Number(payload.version) ===
          Number(selectedSubtitleTrack.version)
      );
    })
  : localizedSubtitles.filter((event) => {
      const payload = event.payload || {};

      if (event.event_type !== "subtitle") {
        return false;
      }

      if (subtitleLanguage === "en") {
        return (
          (!payload.language || payload.language === "en") &&
          payload.variant !== "localized"
        );
      }

      return payload.language === subtitleLanguage;
    });

// Find the subtitle active at the current playback position
const activeSubtitle = selectedSubtitleEvents.find((event) => {
  const payload = event.payload || {};

  const start = Number(
    payload.start_seconds ?? event.ts_seconds
  );

  const end = Number(
    payload.end_seconds ?? start + 3
  );

  return (
    Number.isFinite(start) &&
    Number.isFinite(end) &&
    currentPosition >= start &&
    currentPosition <= (end > start ? end : start + 3)
  );
});

  // Handle YouTube player ready
  const handleYouTubeReady = (event) => {
    youtubePlayerRef.current = event.target;

    lastObservedTime.current = null;
    lastObservedAt.current = null;
    lastObservedState.current = null;

    console.log("YouTube player ready");
  };

  // Apply playback commands received from the host
  useEffect(() => {
    if (!playbackCommand) return;

    const { type, position, status } = playbackCommand;

    isApplyingRemoteCommand.current = true;

    if (remoteCommandTimeout.current) {
      clearTimeout(remoteCommandTimeout.current);
    }

    const validPosition =
      typeof position === "number" &&
      Number.isFinite(position) &&
      position >= 0;

    const applyDriftCorrection = (playerPosition, seek, setRate) => {
      if (!validPosition) return;

      const driftSeconds = position - playerPosition;
      if (Math.abs(driftSeconds) > 1.5) {
        seek(position);
        return;
      }

      if (Math.abs(driftSeconds) > 0.1 && status === "playing") {
        setRate(driftSeconds > 0 ? 1.05 : 0.95);
        if (playbackRateTimeout.current) {
          clearTimeout(playbackRateTimeout.current);
        }
        playbackRateTimeout.current = setTimeout(() => {
          setRate(1);
          playbackRateTimeout.current = null;
        }, 1000);
      } else if (playbackRateTimeout.current) {
        clearTimeout(playbackRateTimeout.current);
        playbackRateTimeout.current = null;
        setRate(1);
      }
    };

    if (isYouTube && youtubePlayerRef.current) {
      const player = youtubePlayerRef.current;

      if (type === "sync_correction") {
        const playerPosition = player.getCurrentTime();
        if (validPosition && Math.abs(playerPosition - position) > 0.5) {
          player.seekTo(position, true);
        }
        if (status === "playing") {
          player.playVideo();
        } else if (status === "paused" || status === "buffering") {
          player.pauseVideo();
        }
      } else if (type === "initial_sync") {
        const playerPosition = player.getCurrentTime();
        if (validPosition && Math.abs(playerPosition - position) > 0.25) {
          player.seekTo(position, true);
        }
        if (status === "playing") {
          player.playVideo();
        } else {
          player.pauseVideo();
        }
      } else if (type === "buffering") {
        player.pauseVideo();
      } else if (type === "sync") {
        const playerPosition = player.getCurrentTime();

        if (
          validPosition &&
          Math.abs(playerPosition - position) > 1.5
        ) {
          player.seekTo(position, true);
        }

        const playerState = player.getPlayerState();

        if (status === "playing" && playerState !== 1) {
          player.playVideo();
        } else if (status === "paused" && playerState !== 2) {
          player.pauseVideo();
        }
      } else {
        if (validPosition) {
          player.seekTo(position, true);
        }

        if (type === "play") {
          player.playVideo();
        } else if (type === "pause") {
          player.pauseVideo();
        }
      }

      if (validPosition) {
        lastObservedTime.current = position;
        lastObservedAt.current = Date.now();
      }
    } else if (videoRef.current) {
      const video = videoRef.current;

      if (type === "sync_correction") {
        applyDriftCorrection(
          video.currentTime,
          (target) => {
            video.currentTime = target;
          },
          (rate) => {
            video.playbackRate = rate;
          }
        );
        if (status === "playing" && video.paused) {
          video.play().catch((error) => {
            console.error("Unable to resume synchronized video:", error);
          });
        } else if (
          (status === "paused" || status === "buffering") &&
          !video.paused
        ) {
          video.pause();
        }
      } else if (type === "initial_sync") {
        if (
          validPosition &&
          Math.abs(video.currentTime - position) > 0.25
        ) {
          video.currentTime = position;
        }
        if (status === "playing" && video.paused) {
          video.play().catch((error) => {
            console.error("Unable to resume synchronized video:", error);
          });
        } else if (status !== "playing" && !video.paused) {
          video.pause();
        }
      } else if (type === "buffering") {
        video.pause();
      } else if (type === "sync") {
        if (
          validPosition &&
          Math.abs(video.currentTime - position) > 1.5
        ) {
          video.currentTime = position;
        }

        if (status === "playing" && video.paused) {
          video.play().catch((error) => {
            console.error(
              "Unable to resume synchronized video:",
              error
            );
          });
        } else if (status === "paused" && !video.paused) {
          video.pause();
        }
      } else {
        if (validPosition) {
          video.currentTime = position;
        }

        if (type === "play") {
          video.play().catch((error) => {
            console.error(
              "Unable to play synchronized video:",
              error
            );
          });
        } else if (type === "pause") {
          video.pause();
        }
      }
    }

    remoteCommandTimeout.current = setTimeout(() => {
      isApplyingRemoteCommand.current = false;
      remoteCommandTimeout.current = null;
    }, 1000);
  }, [playbackCommand, isYouTube]);

  // Clean up remote command timeout
  useEffect(() => {
    return () => {
      if (remoteCommandTimeout.current) {
        clearTimeout(remoteCommandTimeout.current);
      }
      if (playbackRateTimeout.current) {
        clearTimeout(playbackRateTimeout.current);
      }
    };
  }, []);

  // Detect manual YouTube seeking
  useEffect(() => {
    if (!isYouTube || !isHost) return;

    const interval = setInterval(() => {
      const player = youtubePlayerRef.current;

      if (!player || isApplyingRemoteCommand.current) return;

      const currentTime = player.getCurrentTime();
      const playerState = player.getPlayerState();
      const now = Date.now();

      if (playerState !== 1 && playerState !== 2) {
        lastObservedTime.current = null;
        lastObservedAt.current = null;
        lastObservedState.current = playerState;
        return;
      }

      if (
        lastObservedTime.current === null ||
        lastObservedAt.current === null ||
        lastObservedState.current !== playerState
      ) {
        lastObservedTime.current = currentTime;
        lastObservedAt.current = now;
        lastObservedState.current = playerState;
        return;
      }

      const elapsed =
        (now - lastObservedAt.current) / 1000;

      const expectedTime =
        lastObservedTime.current +
        (playerState === 1 ? elapsed : 0);

      const drift = Math.abs(currentTime - expectedTime);

      if (drift > 2) {
        console.log("Manual SEEK detected:", currentTime);
        onSeek(currentTime);
      }

      lastObservedTime.current = currentTime;
      lastObservedAt.current = now;
      lastObservedState.current = playerState;
    }, 500);

    return () => clearInterval(interval);
  }, [isYouTube, isHost, onSeek]);

  // Track local playback position for AI Assistant
  useEffect(() => {
    const interval = setInterval(() => {
      let position = null;
      let isPlaying = false;

      if (isYouTube && youtubePlayerRef.current) {
        const player = youtubePlayerRef.current;
        const state = player.getPlayerState();

        isPlaying = state === 1;
        position = player.getCurrentTime();
      } else if (videoRef.current) {
        const video = videoRef.current;

        isPlaying = !video.paused && !video.ended;
        position = video.currentTime;
      }

      if (
        isPlaying &&
        typeof position === "number" &&
        Number.isFinite(position)
      ) {
        onPosition(position);
      }
    }, 500);

    return () => clearInterval(interval);
  }, [isYouTube, onPosition]);

  // Handle YouTube player state changes
  const handleYouTubeStateChange = (event) => {
    if (!isHost || isApplyingRemoteCommand.current) return;

    const player = event.target;
    const position = player.getCurrentTime();

    if (event.data === 1) {
      onPlay(position);
    } else if (event.data === 2) {
      onPause(position);
    }
  };

  // HTML5 video handlers
  const handlePlay = () => {
    if (
      isHost &&
      !isApplyingRemoteCommand.current &&
      videoRef.current
    ) {
      onPlay(videoRef.current.currentTime);
    }
  };

  const handlePause = () => {
    if (
      isHost &&
      !isApplyingRemoteCommand.current &&
      videoRef.current
    ) {
      onPause(videoRef.current.currentTime);
    }
  };

  const handleSeek = () => {
    if (
      isHost &&
      !isApplyingRemoteCommand.current &&
      videoRef.current
    ) {
      onSeek(videoRef.current.currentTime);
    }
  };

  // YouTube player options
  const youtubeOptions = {
    width: "100%",
    height: "450",
    playerVars: {
      autoplay: 0,
      controls: isHost ? 1 : 0,
      enablejsapi: 1,
      origin: window.location.origin,
    },
  };

  return (
    <div className="video-player">
      {isYouTube && youtubeId ? (
        <YouTube
          videoId={youtubeId}
          opts={youtubeOptions}
          onReady={handleYouTubeReady}
          onStateChange={handleYouTubeStateChange}
        />
      ) : (
        <video
          ref={videoRef}
          src={videoUrl}
          controls={isHost}
          playsInline
          width="100%"
          onPlay={handlePlay}
          onPause={handlePause}
          onSeeked={handleSeek}
        >
          Your browser does not support HTML5 video.
        </video>
      )}

      {/* Selected language subtitle */}
      {activeSubtitle && (
        <div className="subtitle-overlay">
          {activeSubtitle.payload.text}
        </div>
      )}

      {!isHost && (
        <p className="sync-message">
          Watching in sync with the host
        </p>
      )}

      {isYouTube && (
        <p className="sync-message">
          YouTube trailer preview
        </p>
      )}
    </div>
  );
}

export default VideoPlayer;
