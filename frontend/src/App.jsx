
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/authContextValue";

import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import "./App.css";
import WatchRooms from "./pages/WatchRooms";
import WatchRoomDetails from "./pages/WatchRoomDetails";
import MovieDiscovery from "./pages/MovieDiscovery";
import ProtectedRoute from "./components/ProtectedRoute";
import AdminTimeline from "./pages/AdminTimeline";
import TitleDetails from "./pages/TitleDetails";

const AppRoutes = () => {
  const { user, loading } = useAuth();

  if (loading) {
    return <h2>Loading...</h2>;
  }

  return (
    <Routes>
      <Route
        path="/"
        element={<Navigate to={user ? "/dashboard" : "/login"} />}
      />

      <Route path="/login" element={<Login />} />

      <Route path="/register" element={<Register />} />

      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      />
      <Route
  path="/watch-rooms"
  element={
    <ProtectedRoute>
      <WatchRooms />
    </ProtectedRoute>
  }
/>

<Route
  path="/watch-rooms/:roomId"
  element={
    <ProtectedRoute>
      <WatchRoomDetails />
    </ProtectedRoute>
  }
/>

<Route
  path="/movies"
  element={
    <ProtectedRoute>
      <MovieDiscovery />
    </ProtectedRoute>
  }
/>
      <Route
        path="/admin/timeline"
        element={
          <ProtectedRoute roles={["admin"]}>
            <AdminTimeline />
          </ProtectedRoute>
        }
      />
      <Route
        path="/titles/:titleId"
        element={
          <ProtectedRoute>
            <TitleDetails />
          </ProtectedRoute>
        }
      />
    </Routes>
  );
};

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
