
import { useState } from "react";
import api from "../services/api";

function AIAssistant({ roomId, currentPosition }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const askQuestion = async (e) => {
    e.preventDefault();

    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || loading) return;

    setError("");
    setLoading(true);

    const userMessage = {
      role: "user",
      text: trimmedQuestion,
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");

    try {
      const response = await api.post(
        `/watch-spaces/${roomId}/ai/ask`,
        {
          currentTs: Math.floor(currentPosition),
          question: trimmedQuestion,
        }
      );

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: response.data.answer,
          sourceEvents: response.data.sourceEvents || [],
        },
      ]);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to get an answer. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ai-assistant">
      <div className="ai-assistant-header">
        <h2>🧠 AI Movie Assistant</h2>
        <p>Ask questions about the movie you're watching.</p>
      </div>

      <div className="ai-assistant-messages">
        {messages.length === 0 && (
          <p className="ai-assistant-empty">
            Ask me something about the current movie scene!
          </p>
        )}

        {messages.map((message, index) => (
          <div
            key={index}
            className={`ai-message ${message.role}`}
          >
            <strong>
              {message.role === "user" ? "You" : "AI Assistant"}
            </strong>

            <p>{message.text}</p>

            {message.sourceEvents?.length > 0 && (
              <div className="ai-sources">
                <strong>Timeline sources</strong>

                {message.sourceEvents.map((source) => (
                  <div key={source.event_id} className="ai-source">
                    <span>
                      Event #{source.event_id} ·{" "}
                      {Math.floor(source.timestamp_seconds / 60)}:
                      {String(source.timestamp_seconds % 60).padStart(2, "0")}
                    </span>

                    <p>{source.source_excerpt}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <p className="ai-loading">
            AI is thinking...
          </p>
        )}
      </div>

      {error && <p className="ai-error">{error}</p>}

      <form onSubmit={askQuestion} className="ai-question-form">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about this movie..."
          maxLength={500}
          disabled={loading}
        />

        <button
          type="submit"
          disabled={loading || !question.trim()}
        >
          {loading ? "Thinking..." : "Ask AI"}
        </button>
      </form>

      <small>
        Current movie position: {Math.floor(currentPosition)} seconds
      </small>
    </div>
  );
}

export default AIAssistant;
