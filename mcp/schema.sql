-- team-context database schema. The MCP server runs this at startup; every statement is idempotent.
-- The lock stops two servers starting at the same moment from running it at the same time.
SELECT pg_advisory_xact_lock(727274);

CREATE TABLE IF NOT EXISTS notes (
    id          bigserial   PRIMARY KEY,
    author      text        NOT NULL,
    title       text        NOT NULL,
    project     text        NOT NULL DEFAULT '',
    branch      text        NOT NULL DEFAULT '',
    summary     text        NOT NULL,
    files       text[]      NOT NULL DEFAULT '{}',
    tags        text[]      NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    search      tsvector
);

-- Added in 0.3.0: where the work stands, and the commit the note was written at.
ALTER TABLE notes ADD COLUMN IF NOT EXISTS status     text NOT NULL DEFAULT '';
ALTER TABLE notes ADD COLUMN IF NOT EXISTS commit_sha text NOT NULL DEFAULT '';

-- Added in 0.5.0: notes a newer note replaces, and readers' feedback (one rating per person per note).
ALTER TABLE notes ADD COLUMN IF NOT EXISTS supersedes text[] NOT NULL DEFAULT '{}';
CREATE TABLE IF NOT EXISTS feedback (
    note_id  bigint      NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    rater    text        NOT NULL,
    rating   text        NOT NULL CHECK (rating IN ('helpful', 'outdated', 'wrong')),
    comment  text        NOT NULL DEFAULT '',
    at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (note_id, rater)
);

-- Keyword search: title counts most, then project and tags, then the note text and file names.
CREATE OR REPLACE FUNCTION notes_search_update() RETURNS trigger AS $$
BEGIN
    NEW.search :=
        setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(NEW.project, '') || ' ' || array_to_string(NEW.tags, ' ')), 'B') ||
        setweight(to_tsvector('english', coalesce(NEW.summary, '') || ' ' || array_to_string(NEW.files, ' ')), 'C');
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER notes_search_trigger
    BEFORE INSERT OR UPDATE ON notes
    FOR EACH ROW EXECUTE FUNCTION notes_search_update();

CREATE INDEX IF NOT EXISTS notes_search_idx  ON notes USING gin (search);
CREATE INDEX IF NOT EXISTS notes_project_idx ON notes (lower(project));
CREATE INDEX IF NOT EXISTS notes_created_idx ON notes (created_at DESC);
