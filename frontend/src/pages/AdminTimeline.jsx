import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../services/api";

function AdminTimeline() {
  const navigate = useNavigate();
  const [titles, setTitles] = useState([]);
  const [titleId, setTitleId] = useState("");
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/titles/")
      .then((response) => setTitles(response.data))
      .catch((err) => setError(err.response?.data?.detail || "Unable to load titles"));
  }, []);

  const upload = async (event) => {
    event.preventDefault();
    setStatus("");
    setError("");
    if (!titleId || !file) {
      setError("Select a title and timeline file.");
      return;
    }

    const form = new FormData();
    form.append("file", file);
    try {
      const response = await api.post(
        `/titles/${titleId}/timeline/upload`,
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      setStatus(
        `Uploaded ${response.data.events_created} validated timeline events.`
      );
    } catch (err) {
      setError(err.response?.data?.detail || "Timeline upload failed.");
    }
  };

  return (
    <main className="dashboard-content">
      <button onClick={() => navigate("/dashboard")}>Back to Dashboard</button>
      <h1>Admin Timeline Upload</h1>
      {error && <p className="room-error">{error}</p>}
      {status && <p className="room-success">{status}</p>}
      <form onSubmit={upload} className="room-form">
        <label htmlFor="title">Title</label>
        <select
          id="title"
          value={titleId}
          onChange={(event) => setTitleId(event.target.value)}
        >
          <option value="">Select a title</option>
          {titles.map((title) => (
            <option key={title.id} value={title.id}>
              {title.name}
            </option>
          ))}
        </select>
        <label htmlFor="timeline-file">JSON or YAML timeline</label>
        <input
          id="timeline-file"
          type="file"
          accept=".json,.yaml,.yml"
          onChange={(event) => setFile(event.target.files?.[0] || null)}
        />
        <button type="submit">Upload Timeline</button>
      </form>
    </main>
  );
}

export default AdminTimeline;
