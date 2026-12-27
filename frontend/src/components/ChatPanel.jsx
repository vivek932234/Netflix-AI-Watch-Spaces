import { useEffect, useRef, useState } from "react";

function formatMessageTime(value) {
  if (!value) return "";

  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function ChatPanel({
  messages,
  onSendMessage,
  onTyping,
  onReaction,
  typingUsers = [],
  currentUser,
  onlineCount,
}) {
  const [message, setMessage] = useState("");
  const messagesEndRef = useRef(null);
  const messageInputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, typingUsers]);

  const handleSubmit = (event) => {
    event.preventDefault();

    const trimmedMessage = message.trim();
    if (!trimmedMessage) return;

    onSendMessage(trimmedMessage);
    setMessage("");
    if (messageInputRef.current) {
      messageInputRef.current.style.height = "42px";
    }
    onTyping?.(false);
  };

  const handleMessageChange = (event) => {
    const input = event.target;
    setMessage(input.value);
    input.style.height = "42px";
    input.style.height = `${Math.min(input.scrollHeight, 112)}px`;
    onTyping?.(Boolean(input.value.trim()));
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  };

  return (
    <section className="chat-panel" aria-label="Watch Space Chat">
      <header className="chat-header">
        <div className="chat-heading">
          <span className="chat-heading-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path
                d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-6.5a7.5 7.5 0 1 1 17-3Z"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
              <path
                d="M8 11h.01M12 11h.01M16 11h.01"
                stroke="currentColor"
                strokeWidth="2.3"
                strokeLinecap="round"
              />
            </svg>
          </span>
          <div>
            <h3>Watch Space Chat</h3>
            <p>Share the moment with your group</p>
          </div>
        </div>

        {Number.isInteger(onlineCount) && (
          <div className="chat-online-count" aria-label={`${onlineCount} participants online`}>
            <span className="chat-online-dot" aria-hidden="true" />
            <span>{onlineCount} online</span>
          </div>
        )}
      </header>

      <div className="chat-messages" role="log" aria-live="polite" aria-relevant="additions">
        {messages.length === 0 ? (
          <div className="chat-empty-state">
            <span className="chat-empty-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none">
                <path
                  d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-6.5a7.5 7.5 0 1 1 17-3Z"
                  stroke="currentColor"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            <strong>It&apos;s a little quiet in here</strong>
            <p>Start the conversation with your watch party.</p>
          </div>
        ) : (
          messages.map((msg) => {
            const isOwnMessage =
              currentUser?.id != null &&
              String(msg.user_id) === String(currentUser.id);
            const time = formatMessageTime(msg.created_at);

            return (
              <article
                key={msg.id}
                className={`chat-message${isOwnMessage ? " own-message" : ""}`}
              >
                <div className="chat-message-meta">
                  <strong>{msg.username || "Participant"}</strong>
                  {time && (
                    <time dateTime={msg.created_at}>{time}</time>
                  )}
                </div>
                <p>{msg.message}</p>
              </article>
            );
          })
        )}

        {typingUsers.length > 0 && (
          <p className="chat-typing-indicator" aria-live="polite">
            <span className="chat-typing-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            {typingUsers.join(", ")} typing...
          </p>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={handleSubmit} className="chat-form">
        <div className="chat-composer">
          <button
            type="button"
            className="chat-reaction-button"
            onClick={() => onReaction?.("👍")}
            aria-label="Send thumbs up reaction"
            title="Send a thumbs up"
          >
            <span aria-hidden="true">👍</span>
          </button>

          <span className="chat-composer-divider" aria-hidden="true" />

          <textarea
            ref={messageInputRef}
            value={message}
            onChange={handleMessageChange}
            onKeyDown={handleKeyDown}
            placeholder="Type a message..."
            aria-label="Type a message"
            maxLength={1000}
            rows={1}
          />

          <button
            type="submit"
            className="chat-send-button"
            disabled={!message.trim()}
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="m21 3-7.2 18-3.5-7.3L3 10.2 21 3Z"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
              <path
                d="M10.3 13.7 15 9"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
            <span>Send</span>
          </button>
        </div>
        <p className="chat-composer-hint">
          <kbd>Enter</kbd> to send <span aria-hidden="true">|</span>{" "}
          <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line
        </p>
      </form>
    </section>
  );
}

export default ChatPanel;
