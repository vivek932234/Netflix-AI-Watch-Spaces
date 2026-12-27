import uuid
from unittest.mock import AsyncMock

from app.models.title import Title
from app.models.user import User
from app.models.interaction import Interaction
from app.models.session_analytics import SessionAnalytics
from app.models.watch_space import WatchSpace
from app.models.watch_space_participant import WatchSpaceParticipant
from app.models.subtitle_track import SubtitleTrack
from app.models.narrative_variation import VariationVote
from app.models.timeline_event import TimelineEvent
from app.core.security import create_access_token
from app.routers import ai_qa
from app.services.recommendation_service import generate_recommendations
from app.services.tmdb_service import tmdb_service
from app.services.websocket_manager import manager as websocket_manager


def create_user(db, role="viewer"):
    user = User(
        username=f"user-{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex}@example.com",
        hashed_password="$2b$12$test",
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_headers(user):
    return {
        "Authorization": f"Bearer {create_access_token({'sub': str(user.id)})}",
    }


def test_watch_space_create_join_invalid_and_leave(client, db):
    host = create_user(db)
    title = Title(
        name="Test Title",
        duration_seconds=100,
        video_asset_url="/test.mp4",
    )
    db.add(title)
    db.commit()
    db.refresh(title)

    created = client.post(
        "/watch-spaces/",
        json={
            "room_name": "Test Room",
            "title_id": title.id,
            "max_participants": 5,
            "is_private": True,
            "ai_verbosity": "normal",
            "voting_enabled": True,
        },
        headers=auth_headers(host),
    )
    assert created.status_code == 201
    room = created.json()

    invalid = client.post(
        "/watch-spaces/join",
        json={"invite_code": "NX-INVALID"},
        headers=auth_headers(create_user(db)),
    )
    assert invalid.status_code == 404

    participant = create_user(db)
    joined = client.post(
        "/watch-spaces/join",
        json={"invite_code": room["invite_code"]},
        headers=auth_headers(participant),
    )
    assert joined.status_code == 200

    left = client.post(
        f"/watch-spaces/{room['id']}/leave",
        headers=auth_headers(participant),
    )
    assert left.status_code == 200


def test_watch_space_capacity_is_enforced(client, db):
    host = create_user(db)
    room_response = client.post(
        "/watch-spaces/",
        json={"room_name": "Capacity room", "max_participants": 2},
        headers=auth_headers(host),
    )
    assert room_response.status_code == 201
    invite_code = room_response.json()["invite_code"]

    first_join = client.post(
        "/watch-spaces/join",
        json={"invite_code": invite_code},
        headers=auth_headers(create_user(db)),
    )
    second_join = client.post(
        "/watch-spaces/join",
        json={"invite_code": invite_code},
        headers=auth_headers(create_user(db)),
    )
    assert first_join.status_code == 200
    assert second_join.status_code == 400
    assert "maximum capacity" in second_join.json()["detail"]


def test_admin_timeline_upload_requires_admin(client, db):
    title = Title(
        name="Timeline Test",
        duration_seconds=100,
    )
    db.add(title)
    db.commit()
    db.refresh(title)

    viewer = create_user(db, role="VIEWER")
    viewer_response = client.post(
        f"/titles/{title.id}/timeline/upload",
        files={
            "file": (
                "timeline.json",
                b'{"events":[{"ts":10,"type":"trivia","payload":{"text":"Fact"}}]}',
                "application/json",
            )
        },
        headers=auth_headers(viewer),
    )
    assert viewer_response.status_code == 403

    admin = create_user(db, role="ADMIN")
    admin_response = client.post(
        f"/titles/{title.id}/timeline/upload",
        files={
            "file": (
                "timeline.json",
                b'{"events":[{"ts":10,"type":"trivia","payload":{"text":"Fact"}}]}',
                "application/json",
            )
        },
        headers=auth_headers(admin),
    )
    assert admin_response.status_code == 200
    assert admin_response.json()["events_created"] == 1


def test_authenticated_recommendations_cold_start_and_after_watch(client, db):
    user = create_user(db)
    popular = Title(
        name=f"Popular-{uuid.uuid4().hex[:6]}",
        duration_seconds=900,
        genre="Science Fiction",
        vote_average=9.0,
    )
    watched = Title(
        name=f"Watched-{uuid.uuid4().hex[:6]}",
        duration_seconds=900,
        genre="Science Fiction",
        vote_average=6.0,
    )
    same_genre = Title(
        name=f"Genre Match-{uuid.uuid4().hex[:6]}",
        duration_seconds=900,
        genre="Science Fiction",
        vote_average=7.0,
    )
    other_genre = Title(
        name=f"Other Genre-{uuid.uuid4().hex[:6]}",
        duration_seconds=900,
        genre="Romance",
        vote_average=10.0,
    )
    db.add_all([popular, watched, same_genre, other_genre])
    db.commit()
    db.refresh(popular)
    db.refresh(watched)
    db.refresh(same_genre)
    db.refresh(other_genre)

    headers = auth_headers(user)
    cold_start = client.get("/recommendations/", headers=headers)
    assert cold_start.status_code == 200
    cold_start_titles = cold_start.json()["recommendations"]
    assert cold_start_titles
    assert other_genre.id in {title["id"] for title in cold_start_titles}
    assert cold_start_titles[0]["reason"] == "Popular picks to get you started"

    recorded = client.post(
        "/recommendations/interactions",
        json={
            "title_id": watched.id,
            "watched_seconds": 700,
            "completed": True,
            "rating": 5,
            "co_watch_user_ids": [],
        },
        headers=headers,
    )
    assert recorded.status_code == 200

    personalized = client.get("/recommendations/", headers=headers)
    assert personalized.status_code == 200
    titles = personalized.json()["recommendations"]
    assert watched.id not in {title["id"] for title in titles}
    assert "science fiction" in titles[0]["genre"].casefold()
    assert titles[0]["reason"] == "Based on your genres and watch activity"


def test_recommendations_require_authentication(client):
    response = client.get("/recommendations/")
    assert response.status_code == 401


def test_interaction_uses_only_verified_room_co_watchers(client, db):
    user = create_user(db)
    other_user = create_user(db)
    title = Title(
        name=f"Co-watch privacy-{uuid.uuid4().hex[:6]}",
        duration_seconds=600,
    )
    db.add(title)
    db.commit()
    db.refresh(title)

    headers = auth_headers(user)
    interaction_payload = {
        "title_id": title.id,
        "watched_seconds": 100,
        "completed": False,
        "co_watch_user_ids": [other_user.id],
    }
    recorded = client.post(
        "/recommendations/interactions",
        json=interaction_payload,
        headers=headers,
    )
    assert recorded.status_code == 200
    own_interaction = db.query(Interaction).filter(
        Interaction.user_id == user.id,
        Interaction.title_id == title.id,
    ).one()
    assert own_interaction.co_watch_user_ids == []

    co_watch_title = Title(
        name=f"Co-watch candidate-{uuid.uuid4().hex[:6]}",
        duration_seconds=600,
        vote_average=0,
    )
    popular_title = Title(
        name=f"Popular candidate-{uuid.uuid4().hex[:6]}",
        duration_seconds=600,
        vote_average=9,
    )
    db.add_all([co_watch_title, popular_title])
    db.flush()
    db.add(
        Interaction(
            user_id=other_user.id,
            title_id=co_watch_title.id,
            watched_seconds=300,
        )
    )
    own_interaction.co_watch_user_ids = [other_user.id]
    db.commit()
    unverified_scores = {
        item["title"].id: item["score"]
        for item in generate_recommendations(db, user.id)
    }
    assert unverified_scores[co_watch_title.id] < unverified_scores[popular_title.id]

    room = WatchSpace(
        room_name="Verified co-watch room",
        invite_code=f"NX-{uuid.uuid4().hex[:6].upper()}",
        title_id=title.id,
        host_user_id=user.id,
    )
    db.add(room)
    db.flush()
    db.add_all(
        [
            WatchSpaceParticipant(
                watch_space_id=room.id,
                user_id=user.id,
            ),
            WatchSpaceParticipant(
                watch_space_id=room.id,
                user_id=other_user.id,
            ),
        ]
    )
    db.commit()

    recorded = client.post(
        "/recommendations/interactions",
        json={**interaction_payload, "co_watch_user_ids": []},
        headers=headers,
    )
    assert recorded.status_code == 200
    db.refresh(own_interaction)
    assert own_interaction.co_watch_user_ids == [other_user.id]
    verified_scores = {
        item["title"].id: item["score"]
        for item in generate_recommendations(db, user.id)
    }
    assert verified_scores[co_watch_title.id] > verified_scores[popular_title.id]


def test_ending_watch_space_persists_analytics(client, db):
    host = create_user(db)
    title = Title(name=f"End Test-{uuid.uuid4().hex[:6]}", duration_seconds=900)
    db.add(title)
    db.commit()
    db.refresh(title)

    created = client.post(
        "/watch-spaces/",
        json={
            "room_name": "End test room",
            "title_id": title.id,
            "max_participants": 5,
            "is_private": True,
            "ai_verbosity": "normal",
            "voting_enabled": False,
        },
        headers=auth_headers(host),
    )
    assert created.status_code == 201
    room_id = created.json()["id"]

    started = client.post(
        f"/watch-spaces/{room_id}/start",
        headers=auth_headers(host),
    )
    assert started.status_code == 200
    db.refresh(db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).one())
    assert db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).one().started_at is not None

    ended = client.post(
        f"/watch-spaces/{room_id}/end",
        headers=auth_headers(host),
    )
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"

    analytics = db.query(SessionAnalytics).filter(
        SessionAnalytics.watch_space_id == room_id
    ).one()
    assert analytics.duration_seconds >= 0
    assert analytics.peak_concurrent_participants >= 1


def test_dashboard_history_and_past_room_analytics(client, db):
    host = create_user(db)
    participant = create_user(db)
    title = Title(
        name=f"Dashboard history-{uuid.uuid4().hex[:6]}",
        duration_seconds=900,
        genre="Drama",
        poster_path="/history.jpg",
    )
    db.add(title)
    db.commit()
    db.refresh(title)

    host_headers = auth_headers(host)
    participant_headers = auth_headers(participant)
    created = client.post(
        "/watch-spaces/",
        json={"room_name": "Dashboard history room", "title_id": title.id},
        headers=host_headers,
    )
    room_id = created.json()["id"]
    invite_code = created.json()["invite_code"]
    assert client.post(
        f"/watch-spaces/{room_id}/start",
        headers=host_headers,
    ).status_code == 200
    assert client.post(
        "/watch-spaces/join",
        json={"invite_code": invite_code},
        headers=participant_headers,
    ).status_code == 200
    assert client.post(
        f"/watch-spaces/{room_id}/leave",
        headers=participant_headers,
    ).status_code == 200
    assert client.post(
        f"/watch-spaces/{room_id}/end",
        headers=host_headers,
    ).status_code == 200

    rooms_response = client.get(
        "/watch-spaces/my-rooms",
        headers=participant_headers,
    )
    past_room = next(
        room for room in rooms_response.json()["rooms"]
        if room["id"] == room_id
    )
    assert past_room["status"] == "ended"
    assert past_room["is_member"] is False

    analytics = client.get(
        f"/watch-spaces/{room_id}/analytics",
        headers=participant_headers,
    )
    assert analytics.status_code == 200
    assert analytics.json()["peak_concurrent_participants"] == 2

    recorded = client.post(
        "/recommendations/interactions",
        json={
            "title_id": title.id,
            "watched_seconds": 500,
            "completed": False,
            "co_watch_user_ids": [],
        },
        headers=participant_headers,
    )
    assert recorded.status_code == 200
    history = client.get(
        "/recommendations/history",
        headers=participant_headers,
    )
    assert history.status_code == 200
    assert history.json()["history"][0]["title_id"] == title.id


def test_subtitle_upload_versions_and_host_authorization(client, db):
    host = create_user(db)
    viewer = create_user(db)
    title = Title(
        name=f"Subtitle upload-{uuid.uuid4().hex[:6]}",
        duration_seconds=300,
        trailer_url="https://www.youtube.com/embed/abcdefghijk",
    )
    db.add(title)
    db.commit()
    db.refresh(title)
    room = client.post(
        "/watch-spaces/",
        json={"room_name": "Subtitle upload room", "title_id": title.id},
        headers=auth_headers(host),
    )
    assert room.status_code == 201

    subtitle_file = (
        "captions.srt",
        b"1\n00:00:01,000 --> 00:00:03,000\nHello there\n",
        "application/x-subrip",
    )
    upload_url = f"/titles/{title.id}/upload-subtitle-track"
    form = {"language": "en", "track_id": "main", "version": "1"}
    denied = client.post(
        upload_url,
        data=form,
        files={"file": subtitle_file},
        headers=auth_headers(viewer),
    )
    assert denied.status_code == 403

    first = client.post(
        upload_url,
        data=form,
        files={"file": subtitle_file},
        headers=auth_headers(host),
    )
    assert first.status_code == 200
    duplicate = client.post(
        upload_url,
        data=form,
        files={"file": subtitle_file},
        headers=auth_headers(host),
    )
    assert duplicate.status_code == 409

    second = client.post(
        upload_url,
        data={**form, "version": "2"},
        files={"file": subtitle_file},
        headers=auth_headers(host),
    )
    assert second.status_code == 200
    tracks = db.query(SubtitleTrack).filter(
        SubtitleTrack.title_id == title.id
    ).order_by(SubtitleTrack.version.asc()).all()
    assert [track.is_active for track in tracks] == [False, True]


def test_narrative_variation_duplicate_vote_and_tie_break(client, db):
    host = create_user(db, role="admin")
    participant = create_user(db)
    title = Title(
        name=f"Variation test-{uuid.uuid4().hex[:6]}",
        duration_seconds=300,
    )
    db.add(title)
    db.commit()
    db.refresh(title)
    room_response = client.post(
        "/watch-spaces/",
        json={"room_name": "Variation room", "title_id": title.id},
        headers=auth_headers(host),
    )
    room_id = room_response.json()["id"]
    assert client.post(
        "/watch-spaces/join",
        json={"invite_code": room_response.json()["invite_code"]},
        headers=auth_headers(participant),
    ).status_code == 200
    variation_response = client.post(
        f"/titles/{title.id}/variations",
        json={
            "ts_seconds": 120,
            "label": "Choose a response",
            "options": ["Option one", "Option two"],
        },
        headers=auth_headers(host),
    )
    assert variation_response.status_code == 200
    variation_id = variation_response.json()["variation_id"]

    opened = client.post(
        f"/watch-spaces/{room_id}/variations/{variation_id}/open",
        headers=auth_headers(host),
    )
    assert opened.status_code == 200
    options = sorted(option["id"] for option in opened.json()["options"])
    vote = client.post(
        f"/watch-spaces/{room_id}/variations/{variation_id}/vote",
        params={"option_id": options[0]},
        headers=auth_headers(participant),
    )
    duplicate = client.post(
        f"/watch-spaces/{room_id}/variations/{variation_id}/vote",
        params={"option_id": options[1]},
        headers=auth_headers(participant),
    )
    host_vote = client.post(
        f"/watch-spaces/{room_id}/variations/{variation_id}/vote",
        params={"option_id": options[1]},
        headers=auth_headers(host),
    )
    assert vote.status_code == 200
    assert duplicate.status_code == 409
    assert host_vote.status_code == 200

    closed = client.post(
        f"/watch-spaces/{room_id}/variations/{variation_id}/close",
        headers=auth_headers(host),
    )
    assert closed.status_code == 200
    assert closed.json()["winning_option_id"] == options[0]
    assert db.query(VariationVote).filter(
        VariationVote.variation_id == variation_id
    ).count() == 2


def test_watch_history_requires_authentication(client):
    assert client.get("/recommendations/history").status_code == 401


def test_viewer_can_browse_catalogue_and_create_room_from_tmdb(
    client,
    db,
    monkeypatch,
):
    viewer = create_user(db, role="VIEWER")
    title = Title(
        name="Existing catalogue title",
        duration_seconds=100,
    )
    db.add(title)
    db.commit()
    db.refresh(title)
    headers = auth_headers(viewer)

    catalogue = client.get("/titles/", headers=headers)
    details = client.get(f"/titles/{title.id}", headers=headers)
    assert catalogue.status_code == 200
    assert details.status_code == 200
    assert details.json()["name"] == title.name

    movie_data = {
        "id": 550001,
        "title": "TMDB Watch Party Title",
        "runtime": 120,
        "overview": "A test description",
        "genres": [{"name": "Drama"}],
        "poster_path": "/poster.jpg",
        "backdrop_path": "/backdrop.jpg",
        "release_date": "2026-01-01",
        "vote_average": 8.2,
        "trailer_url": "https://www.youtube.com/embed/test",
    }
    popular_results = {"results": [{"id": movie_data["id"]}]}
    monkeypatch.setattr(
        "app.routers.tmdb.tmdb_service.get_popular_movies",
        AsyncMock(return_value=popular_results),
    )
    tmdb_catalogue = client.get(
        "/tmdb/movies/popular",
        headers=headers,
    )
    assert tmdb_catalogue.status_code == 200
    assert tmdb_catalogue.json() == popular_results

    monkeypatch.setattr(
        "app.routers.watch_spaces.tmdb_service.get_movie_details",
        AsyncMock(return_value=movie_data),
    )
    tmdb_details = client.get(
        f"/tmdb/movies/{movie_data['id']}",
        headers=headers,
    )
    assert tmdb_details.status_code == 200
    assert tmdb_details.json()["title"] == movie_data["title"]

    created = client.post(
        "/watch-spaces/from-tmdb",
        json={
            "room_name": "Viewer TMDB room",
            "tmdb_id": movie_data["id"],
            "max_participants": 5,
            "is_private": True,
            "ai_verbosity": "normal",
            "voting_enabled": True,
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["host_user_id"] == viewer.id

    persisted_title = db.query(Title).filter(
        Title.tmdb_id == movie_data["id"]
    ).one()
    assert persisted_title.name == movie_data["title"]


def test_catalogue_requires_authentication_and_import_remains_admin_only(
    client,
    db,
    monkeypatch,
):
    assert client.get("/titles/").status_code == 401
    assert client.get("/tmdb/movies/popular").status_code == 401

    viewer = create_user(db, role="viewer")
    viewer_response = client.post(
        "/titles/import/550002",
        headers=auth_headers(viewer),
    )
    assert viewer_response.status_code == 403

    admin = create_user(db, role="ADMIN")
    movie_data = {
        "id": 550002,
        "title": "Admin imported title",
        "runtime": 90,
        "overview": "Admin test title",
        "genres": [{"name": "Thriller"}],
        "poster_path": None,
        "backdrop_path": None,
        "release_date": "2026-01-01",
        "vote_average": 7.5,
        "trailer_url": None,
    }
    monkeypatch.setattr(
        "app.routers.titles.tmdb_service.get_movie_details",
        AsyncMock(return_value=movie_data),
    )
    admin_response = client.post(
        "/titles/import/550002",
        headers=auth_headers(admin),
    )
    assert admin_response.status_code == 200


def test_tmdb_errors_do_not_leak_upstream_details(client, db, monkeypatch):
    viewer = create_user(db)

    async def fail_with_sensitive_detail(_page):
        raise RuntimeError("internal upstream response detail")

    monkeypatch.setattr(
        tmdb_service,
        "get_popular_movies",
        fail_with_sensitive_detail,
    )
    response = client.get(
        "/tmdb/movies/popular",
        headers=auth_headers(viewer),
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "Movie catalog service is unavailable"
    assert "internal upstream response detail" not in response.text


def test_ai_question_retrieves_non_trivia_timeline_context(
    client,
    db,
    monkeypatch,
):
    host = create_user(db)
    title = Title(
        name=f"AI timeline context-{uuid.uuid4().hex[:6]}",
        duration_seconds=300,
    )
    db.add(title)
    db.flush()
    events = [
        TimelineEvent(
            title_id=title.id,
            ts_seconds=10,
            event_type="character",
            payload={"text": "Maya enters the station."},
        ),
        TimelineEvent(
            title_id=title.id,
            ts_seconds=20,
            event_type="glossary",
            payload={"term": "concourse", "definition": "A public hall."},
        ),
        TimelineEvent(
            title_id=title.id,
            ts_seconds=90,
            event_type="character",
            payload={"text": "Future event."},
        ),
    ]
    db.add_all(events)
    db.commit()
    room = client.post(
        "/watch-spaces/",
        json={"room_name": "AI context room", "title_id": title.id},
        headers=auth_headers(host),
    )
    assert room.status_code == 201

    retrieved_types = []

    async def answer_from_retrieved_events(**kwargs):
        retrieved_types.extend(
            event.event_type for event in kwargs["timeline_events"]
        )
        return {
            "answer": "The character is Maya.",
            "source_events": [
                {"event_id": event.id}
                for event in kwargs["timeline_events"]
            ],
        }

    monkeypatch.setattr(
        ai_qa,
        "answer_movie_question",
        answer_from_retrieved_events,
    )
    response = client.post(
        f"/watch-spaces/{room.json()['id']}/ai/ask",
        json={"currentTs": 50, "question": "Who entered the station?"},
        headers=auth_headers(host),
    )
    assert response.status_code == 200
    assert set(retrieved_types) == {"character", "glossary"}


def test_websocket_auth_playback_authorization_chat_and_host_transfer(
    client,
    db,
    websocket_database,
):
    host = create_user(db)
    participant = create_user(db)
    room = WatchSpace(
        room_name="WebSocket regression room",
        invite_code=f"NX-{uuid.uuid4().hex[:6].upper()}",
        host_user_id=host.id,
        status="live",
        max_participants=5,
    )
    db.add(room)
    db.flush()
    db.add_all(
        [
            WatchSpaceParticipant(
                watch_space_id=room.id,
                user_id=host.id,
            ),
            WatchSpaceParticipant(
                watch_space_id=room.id,
                user_id=participant.id,
            ),
        ]
    )
    db.commit()
    room_id = room.id
    host_token = create_access_token({"sub": str(host.id)})
    participant_token = create_access_token({"sub": str(participant.id)})
    websocket_manager.playback_states.pop(room_id, None)

    with client.websocket_connect(
        f"/ws/watch-spaces/{room_id}?token={host_token}"
    ) as host_socket:
        assert host_socket.receive_json()["type"] == "connection"
        assert host_socket.receive_json()["type"] == "user_joined"

        with client.websocket_connect(
            f"/ws/watch-spaces/{room_id}?token={participant_token}"
        ) as participant_socket:
            assert participant_socket.receive_json()["type"] == "connection"
            assert participant_socket.receive_json()["type"] == "user_joined"
            assert host_socket.receive_json()["type"] == "user_joined"

            participant_socket.send_json(
                {"type": "pause", "position": 10}
            )
            unauthorized = participant_socket.receive_json()
            assert unauthorized["type"] == "error"
            assert "Only the host" in unauthorized["message"]

            host_socket.send_json({"type": "play", "position": 10})
            host_play = host_socket.receive_json()
            participant_play = participant_socket.receive_json()
            assert host_play["type"] == "play"
            assert participant_play["type"] == "play"

            participant_socket.send_json(
                {"type": "position", "position": 16}
            )
            correction = participant_socket.receive_json()
            assert correction["type"] == "sync_correction"
            assert correction["status"] == "playing"
            assert correction["drift_ms"] < -100

            participant_socket.send_json(
                {"type": "chat", "message": "Persisted socket message"}
            )
            host_chat = host_socket.receive_json()
            participant_chat = participant_socket.receive_json()
            assert host_chat["message"] == "Persisted socket message"
            assert participant_chat["id"] == host_chat["id"]

            host_socket.close()
            transfer = participant_socket.receive_json()
            assert transfer["type"] == "host_transferred"
            assert transfer["playback_status"] == "paused"

            db.expire_all()
            assert db.query(User).filter(User.id == participant.id).one().role == "viewer"
            assert db.query(WatchSpace).filter(
                WatchSpace.id == room_id
            ).one().host_user_id == participant.id

    db.expire_all()
    assert websocket_manager.playback_states[room_id]["status"] == "paused"
