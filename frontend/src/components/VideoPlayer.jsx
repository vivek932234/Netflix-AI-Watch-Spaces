
import { useRef, useEffect } from "react";

function VideoPlayer({
  videoUrl,
  isHost,
  onPlay = () => {},
  onPause = () => {},
  onSeek = () => {},
  playbackCommand,
}) {
  const videoRef = useRef(null);

  // Apply playback commands received from the host
  useEffect(() => {
    const video = videoRef.current;

    if (!video || !playbackCommand) return;

    const { type, position } = playbackCommand;

    if (
      typeof position === "number" &&
      Math.abs(video.currentTime - position) > 0.5
    ) {
      video.currentTime = position;
    }

    if (type === "play") {
      video.play().catch((error) => {
        console.error("Unable to play synchronized video:", error);
      });
    }

    if (type === "pause") {
      video.pause();
    }
  }, [playbackCommand]);

  const handlePlay = () => {
    if (isHost && videoRef.current) {
      onPlay(videoRef.current.currentTime);
    }
  };

  const handlePause = () => {
    if (isHost && videoRef.current) {
      onPause(videoRef.current.currentTime);
    }
  };

  const handleSeek = () => {
    if (isHost && videoRef.current) {
      onSeek(videoRef.current.currentTime);
    }
  };

  return (
    <div className="video-player">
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

      {!isHost && (
        <p className="sync-message">
          Watching in sync with the host
        </p>
      )}
    </div>
  );
}

export default VideoPlayer;
