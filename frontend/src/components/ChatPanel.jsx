
import { useState } from "react";

function ChatPanel({ messages, onSendMessage, currentUser }) {
  const [message, setMessage] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();

    const trimmedMessage = message.trim();

    if (!trimmedMessage) return;

    onSendMessage(trimmedMessage);
    setMessage("");
  };

  return (
    <div className="chat-panel">
      <h3>Watch Space Chat</h3>

      <div className="chat-messages">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={
              msg.user_id === currentUser?.id
                ? "chat-message own-message"
                : "chat-message"
            }
          >
            <strong>{msg.username}</strong>

            <p>{msg.message}</p>

            <small>
              {msg.created_at
                ? new Date(msg.created_at).toLocaleTimeString()
                : ""}
            </small>
          </div>
        ))}

        {messages.length === 0 && (
          <p>No messages yet. Start the conversation!</p>
        )}
      </div>

      <form onSubmit={handleSubmit} className="chat-form">
        <input
          type="text"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Type a message..."
          maxLength={1000}
        />

        <button type="submit" disabled={!message.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}

export default ChatPanel;
