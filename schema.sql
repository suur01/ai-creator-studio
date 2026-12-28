CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id INTEGER NOT NULL REFERENCES episodes(id),
    retry_of_job_id INTEGER REFERENCES jobs(id),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Processing','Completed','Failed')),
    stage TEXT NOT NULL DEFAULT 'Antrean',
    progress INTEGER NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 100),
    device TEXT NOT NULL CHECK(device IN ('CUDA','CPU')),
    config_json TEXT NOT NULL,
    artifact_dir TEXT UNIQUE,
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TEXT,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(status,id);
CREATE INDEX IF NOT EXISTS jobs_episode ON jobs(episode_id,id);
CREATE TRIGGER IF NOT EXISTS jobs_snapshot_immutable
BEFORE UPDATE OF config_json, device ON jobs
WHEN NEW.config_json != OLD.config_json OR NEW.device != OLD.device
BEGIN
    SELECT RAISE(ABORT, 'Job snapshot is immutable');
END;

BEGIN IMMEDIATE;
CREATE UNIQUE INDEX IF NOT EXISTS episodes_project_id_id ON episodes(project_id,id);
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    episode_id INTEGER,
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
    original_name TEXT NOT NULL CHECK(length(CAST(original_name AS BLOB)) BETWEEN 1 AND 255),
    kind TEXT NOT NULL,
    format TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK(size_bytes > 0),
    storage_path TEXT NOT NULL UNIQUE,
    preview_path TEXT UNIQUE,
    sha256 TEXT NOT NULL CHECK(length(sha256)=64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(project_id,episode_id) REFERENCES episodes(project_id,id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK((kind='image' AND size_bytes<=20971520 AND preview_path IS NOT NULL AND
           ((format='png' AND mime_type='image/png') OR (format IN ('jpg','jpeg') AND mime_type='image/jpeg') OR (format='webp' AND mime_type='image/webp'))) OR
          (kind='audio' AND size_bytes<=104857600 AND preview_path IS NULL AND
           ((format='wav' AND mime_type='audio/wav') OR (format='mp3' AND mime_type='audio/mpeg'))) OR
          (kind='model' AND preview_path IS NULL AND
           ((format='blend' AND mime_type='application/octet-stream' AND size_bytes<=262144000) OR
            (format='glb' AND mime_type='model/gltf-binary' AND size_bytes<=262144000) OR
            (format='gltf' AND mime_type='model/gltf+json' AND size_bytes<=52428800))))
);
CREATE INDEX IF NOT EXISTS assets_scope ON assets(project_id,episode_id,id);
CREATE INDEX IF NOT EXISTS assets_kind ON assets(kind,id);
CREATE TABLE IF NOT EXISTS image_asset_versions (
    task_id INTEGER PRIMARY KEY, asset_id INTEGER NOT NULL UNIQUE REFERENCES assets(id)
);
CREATE TABLE IF NOT EXISTS studio_project_details (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id),
    genre TEXT NOT NULL, renderer_id TEXT NOT NULL, characters TEXT NOT NULL,
    locations TEXT NOT NULL, visual_style TEXT NOT NULL,
    cover_id INTEGER REFERENCES assets(id)
);
CREATE TABLE IF NOT EXISTS studio_episode_details (
    episode_id INTEGER PRIMARY KEY REFERENCES episodes(id),
    story_text TEXT NOT NULL, characters TEXT NOT NULL, locations TEXT NOT NULL,
    sound_notes TEXT NOT NULL, target_seconds INTEGER CHECK(target_seconds BETWEEN 1 AND 3600),
    cover_id INTEGER REFERENCES assets(id), voice_id INTEGER REFERENCES assets(id),
    music_id INTEGER REFERENCES assets(id)
);
CREATE TRIGGER IF NOT EXISTS assets_identity_immutable
BEFORE UPDATE OF id,project_id,episode_id,original_name,kind,format,mime_type,size_bytes,storage_path,preview_path,sha256,created_at ON assets
BEGIN
    SELECT RAISE(ABORT, 'Asset identity is immutable');
END;
COMMIT;