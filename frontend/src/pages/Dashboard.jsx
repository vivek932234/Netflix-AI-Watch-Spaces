
import { useAuth } from "../context/AuthContext";
import { useNavigate } from "react-router-dom";

const Dashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="dashboard-container">
      <nav className="dashboard-navbar">
        <h2>NETFLIX AI</h2>

        <button onClick={handleLogout}>
          Logout
        </button>
      </nav>

      <main className="dashboard-content">
        <h1>
          Welcome, {user?.username || "User"}!
        </h1>

        <p>
          Welcome to Netflix AI Watch Spaces.
        </p>

        <div className="dashboard-cards">

          <div
            className="dashboard-card"
            onClick={() => navigate("/watch-rooms")}
            style={{ cursor: "pointer" }}
          >
            <h3>Watch Rooms</h3>
            <p>Create or join rooms with friends.</p>
            <span>Explore Watch Rooms →</span>
          </div>

          <div className="dashboard-card">
            <h3>AI Recommendations</h3>
            <p>Discover personalized content.</p>
          </div>

          <div className="dashboard-card">
            <h3>Social Watch</h3>
            <p>Watch and interact with friends.</p>
          </div>

        </div>
      </main>
    </div>
  );
};

export default Dashboard;
