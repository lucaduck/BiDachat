-- Use psql. A fresh install and an upgrade share one transaction and one version.
\set ON_ERROR_STOP on
\if :{?revert_bidachat_schema}
\else
    \set revert_bidachat_schema false
\endif

BEGIN;
SET LOCAL search_path = public, pg_catalog;
SELECT pg_advisory_xact_lock(hashtextextended('bidachat.schema_migrations', 0));

CREATE TABLE IF NOT EXISTS schema_migrations (
    migration text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT schema_migrations_name_check CHECK (migration ~ '^[0-9]{3}_[a-z0-9_]+$')
);

\if :revert_bidachat_schema
-- Explicit development reset. The database and unrelated migration history remain.
DROP TABLE IF EXISTS conversation_feedback, conversation_messages, queries,
    conversations, chatbot_documents, document_chunks, documents, chatbots,
    llm_models, auth_sessions, login_attempts, users;
DROP FUNCTION IF EXISTS prevent_llm_model_identity_update();
DROP EXTENSION IF EXISTS vector;
DELETE FROM schema_migrations WHERE migration IN (
    '001_bidachat_schema', '001_initial_schema', '002_login_attempts', '003_widget_settings',
    '004_chatbot_document_associations', '005_conversation_memory', '006_conversation_identity',
    '007_conversation_feedback', '008_jwt_administrator_auth'
);
\else

-- Old installations may have been initialized without a migration ledger.
-- Upgrade only absent features. A partially present or previously recorded
-- feature must never be silently re-created, backfilled or marked complete.
CREATE OR REPLACE FUNCTION pg_temp.needs_install(previous_name text, objects_present boolean[])
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (false = ANY(objects_present)) THEN
        RETURN false;
    END IF;
    IF true = ANY(objects_present) OR EXISTS (
        SELECT 1 FROM schema_migrations WHERE migration IN (previous_name, '001_bidachat_schema')
    ) THEN
        RAISE EXCEPTION 'Incomplete schema for %. Inspect the database before retrying.', previous_name;
    END IF;
    RETURN true;
END
$$;

-- Normalize the psql value before using it as a type modifier.
SELECT :'embedding_dimensions'::integer AS embedding_dimensions \gset
SELECT set_config('bidachat.embedding_dimensions', :'embedding_dimensions', true);
DO $$
BEGIN
    IF current_setting('bidachat.embedding_dimensions')::integer <= 0 THEN
        RAISE EXCEPTION 'EMBEDDING_DIMENSIONS must be positive';
    END IF;
END
$$;

-- Core tables, model identity and vector storage.
SELECT pg_temp.needs_install('001_initial_schema', ARRAY[
    to_regclass('public.users') IS NOT NULL,
    to_regclass('public.auth_sessions') IS NOT NULL,
    to_regclass('public.llm_models') IS NOT NULL,
    to_regclass('public.chatbots') IS NOT NULL,
    to_regclass('public.documents') IS NOT NULL,
    to_regclass('public.document_chunks') IS NOT NULL,
    to_regclass('public.queries') IS NOT NULL,
    to_regclass('public.users_email_unique_idx') IS NOT NULL,
    to_regclass('public.auth_sessions_expires_at_idx') IS NOT NULL,
    to_regclass('public.chatbots_created_by_idx') IS NOT NULL,
    to_regclass('public.chatbots_configured_llm_model_id_idx') IS NOT NULL,
    to_regclass('public.documents_chatbot_id_status_idx') IS NOT NULL,
    to_regclass('public.queries_chatbot_id_received_at_idx') IS NOT NULL,
    to_regclass('public.queries_executed_llm_model_id_idx') IS NOT NULL,
    to_regprocedure('public.prevent_llm_model_identity_update()') IS NOT NULL
]) AS install \gset
\if :install
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
    id uuid PRIMARY KEY,
    email text NOT NULL,
    password_hash text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT users_email_normalized_check
        CHECK (email = lower(btrim(email)) AND length(email) > 0),
    CONSTRAINT users_password_hash_not_empty_check
        CHECK (length(btrim(password_hash)) > 0)
);

CREATE UNIQUE INDEX users_email_unique_idx ON users (lower(email));

CREATE TABLE auth_sessions (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CONSTRAINT auth_sessions_token_hash_not_empty_check
        CHECK (length(btrim(token_hash)) > 0),
    CONSTRAINT auth_sessions_expiration_check
        CHECK (expires_at > created_at),
    CONSTRAINT auth_sessions_revocation_check
        CHECK (revoked_at IS NULL OR revoked_at >= created_at)
);

CREATE INDEX auth_sessions_expires_at_idx ON auth_sessions (expires_at);

CREATE TABLE llm_models (
    id uuid PRIMARY KEY,
    provider text NOT NULL,
    model text NOT NULL,
    CONSTRAINT llm_models_provider_normalized_check
        CHECK (provider = lower(btrim(provider)) AND length(provider) > 0),
    CONSTRAINT llm_models_model_not_empty_check
        CHECK (model = btrim(model) AND length(model) > 0),
    CONSTRAINT llm_models_provider_model_unique UNIQUE (provider, model)
);

CREATE FUNCTION prevent_llm_model_identity_update()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.provider IS DISTINCT FROM OLD.provider
        OR NEW.model IS DISTINCT FROM OLD.model THEN
        RAISE EXCEPTION 'Provider/model combinations are immutable; create a new row'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER llm_models_identity_update_guard
BEFORE UPDATE OF provider, model ON llm_models
FOR EACH ROW EXECUTE FUNCTION prevent_llm_model_identity_update();

CREATE TABLE chatbots (
    id uuid PRIMARY KEY,
    created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    configured_llm_model_id uuid NOT NULL REFERENCES llm_models (id) ON DELETE RESTRICT,
    name text NOT NULL,
    description text,
    behavior_instructions text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chatbots_name_not_empty_check
        CHECK (length(btrim(name)) > 0)
);

CREATE INDEX chatbots_created_by_idx ON chatbots (created_by);
CREATE INDEX chatbots_configured_llm_model_id_idx
    ON chatbots (configured_llm_model_id);

CREATE TABLE documents (
    id uuid PRIMARY KEY,
    chatbot_id uuid NOT NULL REFERENCES chatbots (id) ON DELETE CASCADE,
    original_filename text NOT NULL,
    storage_key text NOT NULL UNIQUE,
    media_type text NOT NULL,
    size_bytes bigint NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    error_code text,
    embedding_model text,
    embedding_dimensions integer,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    processed_at timestamptz,
    CONSTRAINT documents_filename_not_empty_check
        CHECK (length(btrim(original_filename)) > 0),
    CONSTRAINT documents_storage_key_not_empty_check
        CHECK (length(btrim(storage_key)) > 0),
    CONSTRAINT documents_media_type_not_empty_check
        CHECK (length(btrim(media_type)) > 0),
    CONSTRAINT documents_size_check CHECK (size_bytes > 0),
    CONSTRAINT documents_status_check
        CHECK (status IN ('pending', 'processing', 'ready', 'failed')),
    CONSTRAINT documents_embedding_profile_pair_check
        CHECK ((embedding_model IS NULL) = (embedding_dimensions IS NULL)),
    CONSTRAINT documents_embedding_model_not_empty_check
        CHECK (embedding_model IS NULL OR length(btrim(embedding_model)) > 0),
    CONSTRAINT documents_embedding_dimensions_check
        CHECK (embedding_dimensions IS NULL OR embedding_dimensions = :embedding_dimensions),
    CONSTRAINT documents_processed_at_check
        CHECK (processed_at IS NULL OR processed_at >= created_at),
    CONSTRAINT documents_state_check CHECK (
        (
            status = 'pending'
            AND embedding_model IS NULL
            AND processed_at IS NULL
            AND error_code IS NULL
        )
        OR (
            status = 'processing'
            AND embedding_model IS NOT NULL
            AND processed_at IS NULL
            AND error_code IS NULL
        )
        OR (
            status = 'ready'
            AND embedding_model IS NOT NULL
            AND processed_at IS NOT NULL
            AND error_code IS NULL
        )
        OR (
            status = 'failed'
            AND error_code IS NOT NULL
            AND length(btrim(error_code)) > 0
            AND processed_at IS NULL
        )
    )
);

CREATE INDEX documents_chatbot_id_status_idx ON documents (chatbot_id, status);

CREATE TABLE document_chunks (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    page_number integer,
    embedding vector(:embedding_dimensions) NOT NULL,
    CONSTRAINT document_chunks_document_index_unique
        UNIQUE (document_id, chunk_index),
    CONSTRAINT document_chunks_index_check CHECK (chunk_index >= 0),
    CONSTRAINT document_chunks_content_not_empty_check
        CHECK (length(btrim(content)) > 0),
    CONSTRAINT document_chunks_page_number_check
        CHECK (page_number IS NULL OR page_number > 0),
    CONSTRAINT document_chunks_embedding_norm_check
        CHECK (vector_norm(embedding) > 0)
);

CREATE TABLE queries (
    id uuid PRIMARY KEY,
    chatbot_id uuid NOT NULL REFERENCES chatbots (id) ON DELETE CASCADE,
    executed_llm_model_id uuid NOT NULL REFERENCES llm_models (id) ON DELETE RESTRICT,
    question text NOT NULL,
    answer text,
    has_image boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'processing',
    error_code text,
    received_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    response_time_ms bigint,
    CONSTRAINT queries_question_not_empty_check
        CHECK (length(btrim(question)) > 0),
    CONSTRAINT queries_status_check
        CHECK (status IN ('processing', 'completed', 'failed')),
    CONSTRAINT queries_completed_at_check
        CHECK (completed_at IS NULL OR completed_at >= received_at),
    CONSTRAINT queries_response_time_check
        CHECK (response_time_ms IS NULL OR response_time_ms >= 0),
    CONSTRAINT queries_state_check CHECK (
        (
            status = 'processing'
            AND answer IS NULL
            AND error_code IS NULL
            AND completed_at IS NULL
            AND response_time_ms IS NULL
        )
        OR (
            status = 'completed'
            AND answer IS NOT NULL
            AND length(btrim(answer)) > 0
            AND error_code IS NULL
            AND completed_at IS NOT NULL
            AND response_time_ms IS NOT NULL
        )
        OR (
            status = 'failed'
            AND answer IS NULL
            AND error_code IS NOT NULL
            AND length(btrim(error_code)) > 0
            AND (
                (completed_at IS NULL AND response_time_ms IS NULL)
                OR (completed_at IS NOT NULL AND response_time_ms IS NOT NULL)
            )
        )
    )
);

CREATE INDEX queries_chatbot_id_received_at_idx
    ON queries (chatbot_id, received_at);
CREATE INDEX queries_executed_llm_model_id_idx
    ON queries (executed_llm_model_id);
\endif

-- Login attempt limits.
SELECT pg_temp.needs_install('002_login_attempts', ARRAY[
    to_regclass('public.login_attempts') IS NOT NULL
]) AS install \gset
\if :install
CREATE TABLE login_attempts (
    key text PRIMARY KEY,
    failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    window_started_at timestamptz NOT NULL
);
\endif

-- Widget appearance and welcome message.
SELECT pg_temp.needs_install('003_widget_settings', ARRAY[
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.chatbots')
            AND attname = 'widget_settings' AND NOT attisdropped)
]) AS install \gset
\if :install
ALTER TABLE chatbots
    ADD COLUMN widget_settings json NOT NULL DEFAULT '{"primary_color":"#14a8ce","icon":"bot","welcome_message":"Hola, ¿en qué puedo ayudarte con este dashboard?"}';
\endif

-- Shared documents. Backfill only when introducing the associations table.
SELECT pg_temp.needs_install('004_chatbot_document_associations', ARRAY[
    to_regclass('public.chatbot_documents') IS NOT NULL,
    to_regclass('public.chatbot_documents_document_id_idx') IS NOT NULL
]) AS install \gset
\if :install
CREATE TABLE chatbot_documents (
    chatbot_id uuid NOT NULL REFERENCES chatbots (id) ON DELETE CASCADE,
    document_id uuid NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    PRIMARY KEY (chatbot_id, document_id)
);

INSERT INTO chatbot_documents (chatbot_id, document_id)
SELECT chatbot_id, id FROM documents
ON CONFLICT DO NOTHING;

CREATE INDEX chatbot_documents_document_id_idx ON chatbot_documents (document_id);
\endif

-- Conversation memory and query history.
SELECT pg_temp.needs_install('005_conversation_memory', ARRAY[
    to_regclass('public.conversations') IS NOT NULL,
    to_regclass('public.conversation_messages') IS NOT NULL,
    to_regclass('public.conversations_chatbot_origin_expires_idx') IS NOT NULL,
    to_regclass('public.conversations_expires_at_idx') IS NOT NULL,
    to_regclass('public.queries_conversation_received_at_idx') IS NOT NULL,
    to_regclass('public.conversation_messages_conversation_created_idx') IS NOT NULL,
    to_regclass('public.conversation_messages_query_id_idx') IS NOT NULL,
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.queries')
            AND attname = 'conversation_id' AND NOT attisdropped)
]) AS install \gset
\if :install
CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    chatbot_id uuid NOT NULL REFERENCES chatbots (id) ON DELETE CASCADE,
    origin text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_active_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    CONSTRAINT conversations_origin_not_empty_check
        CHECK (length(btrim(origin)) > 0),
    CONSTRAINT conversations_expiration_check
        CHECK (expires_at > created_at),
    CONSTRAINT conversations_last_active_check
        CHECK (last_active_at >= created_at)
);

CREATE INDEX conversations_chatbot_origin_expires_idx
    ON conversations (chatbot_id, origin, expires_at);
CREATE INDEX conversations_expires_at_idx ON conversations (expires_at);

ALTER TABLE queries
    ADD COLUMN conversation_id uuid
    REFERENCES conversations (id) ON DELETE SET NULL;

CREATE INDEX queries_conversation_received_at_idx
    ON queries (conversation_id, received_at)
    WHERE conversation_id IS NOT NULL;

CREATE TABLE conversation_messages (
    id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    query_id uuid REFERENCES queries (id) ON DELETE SET NULL,
    role text NOT NULL,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT conversation_messages_role_check
        CHECK (role IN ('user', 'assistant')),
    CONSTRAINT conversation_messages_content_not_empty_check
        CHECK (length(btrim(content)) > 0)
);

CREATE INDEX conversation_messages_conversation_created_idx
    ON conversation_messages (conversation_id, created_at, id);
CREATE INDEX conversation_messages_query_id_idx
    ON conversation_messages (query_id)
    WHERE query_id IS NOT NULL;
\endif

-- Optional signed visitor identity.
SELECT pg_temp.needs_install('006_conversation_identity', ARRAY[
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.conversations')
            AND attname = 'identity_hash' AND NOT attisdropped),
    EXISTS (SELECT FROM pg_constraint WHERE conrelid = to_regclass('public.conversations')
            AND conname = 'conversations_identity_hash_check')
]) AS install \gset
\if :install
ALTER TABLE conversations ADD COLUMN identity_hash text;
ALTER TABLE conversations ADD CONSTRAINT conversations_identity_hash_check
    CHECK (identity_hash IS NULL OR identity_hash ~ '^[0-9a-f]{64}$');
\endif

-- Voluntary conversation feedback.
SELECT pg_temp.needs_install('007_conversation_feedback', ARRAY[
    to_regclass('public.conversation_feedback') IS NOT NULL,
    to_regclass('public.conversation_feedback_chatbot_offered_idx') IS NOT NULL,
    to_regclass('public.conversation_feedback_comment_retention_idx') IS NOT NULL
]) AS install \gset
\if :install
CREATE TABLE conversation_feedback (
    id uuid PRIMARY KEY,
    chatbot_id uuid NOT NULL REFERENCES chatbots (id) ON DELETE CASCADE,
    conversation_id uuid NOT NULL UNIQUE,
    offered_at timestamptz NOT NULL DEFAULT now(),
    submitted_at timestamptz,
    satisfaction_score smallint,
    resolution text,
    clarity_score smallint,
    comment text,
    CONSTRAINT feedback_satisfaction_check CHECK (satisfaction_score BETWEEN 1 AND 5),
    CONSTRAINT feedback_clarity_check CHECK (clarity_score BETWEEN 1 AND 5),
    CONSTRAINT feedback_resolution_check CHECK (resolution IN ('yes', 'partial', 'no')),
    CONSTRAINT feedback_comment_length_check CHECK (length(comment) <= 1000),
    CONSTRAINT feedback_submission_check CHECK (
        (submitted_at IS NULL AND satisfaction_score IS NULL AND resolution IS NULL
            AND clarity_score IS NULL AND comment IS NULL)
        OR (submitted_at IS NOT NULL AND satisfaction_score IS NOT NULL
            AND submitted_at >= offered_at)
    )
);

CREATE INDEX conversation_feedback_chatbot_offered_idx
    ON conversation_feedback (chatbot_id, offered_at);
CREATE INDEX conversation_feedback_comment_retention_idx
    ON conversation_feedback (submitted_at) WHERE comment IS NOT NULL;
\endif

-- Administrator accounts and rotating sessions.
SELECT pg_temp.needs_install('008_jwt_administrator_auth', ARRAY[
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.users')
            AND attname = 'created_by' AND NOT attisdropped),
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.auth_sessions')
            AND attname = 'refresh_token_hash' AND NOT attisdropped),
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.auth_sessions')
            AND attname = 'family_id' AND NOT attisdropped),
    EXISTS (SELECT FROM pg_attribute WHERE attrelid = to_regclass('public.auth_sessions')
            AND attname = 'replaced_by_id' AND NOT attisdropped),
    EXISTS (SELECT FROM pg_constraint WHERE conrelid = to_regclass('public.auth_sessions')
            AND conname = 'auth_sessions_refresh_token_hash_not_empty_check'),
    to_regclass('public.users_created_by_idx') IS NOT NULL,
    to_regclass('public.auth_sessions_family_id_idx') IS NOT NULL,
    to_regclass('public.auth_sessions_user_family_idx') IS NOT NULL,
    to_regclass('public.auth_sessions_replaced_by_id_idx') IS NOT NULL
]) AS install \gset
\if :install
-- Validate the old layout before invalidating opaque sessions.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_attribute WHERE attrelid = 'auth_sessions'::regclass
        AND attname = 'token_hash' AND NOT attisdropped) THEN
        RAISE EXCEPTION 'Unrecognized auth_sessions layout';
    END IF;
END
$$;

ALTER TABLE users
    ADD COLUMN created_by uuid REFERENCES users (id) ON DELETE SET NULL;
CREATE INDEX users_created_by_idx ON users (created_by);

-- Access tokens from the previous opaque-session model must not survive this change.
DELETE FROM auth_sessions;
ALTER TABLE auth_sessions RENAME COLUMN token_hash TO refresh_token_hash;
ALTER TABLE auth_sessions ADD COLUMN family_id uuid NOT NULL;
ALTER TABLE auth_sessions
    ADD COLUMN replaced_by_id uuid REFERENCES auth_sessions (id) ON DELETE SET NULL;
ALTER TABLE auth_sessions
    RENAME CONSTRAINT auth_sessions_token_hash_not_empty_check
    TO auth_sessions_refresh_token_hash_not_empty_check;

CREATE INDEX auth_sessions_family_id_idx ON auth_sessions (family_id);
CREATE INDEX auth_sessions_user_family_idx ON auth_sessions (user_id, family_id);
CREATE INDEX auth_sessions_replaced_by_id_idx ON auth_sessions (replaced_by_id);
\endif

-- Timing breakdown for RNF-16 (time to first token) and RNF-17 (Top-K
-- retrieval). The columns are nullable and need no backfill, so this block is
-- safe to run on every install and upgrade.
ALTER TABLE queries ADD COLUMN IF NOT EXISTS first_token_ms bigint;
ALTER TABLE queries ADD COLUMN IF NOT EXISTS retrieval_ms bigint;
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'queries'::regclass
        AND conname = 'queries_timing_breakdown_check') THEN
        ALTER TABLE queries ADD CONSTRAINT queries_timing_breakdown_check CHECK (
            (first_token_ms IS NULL OR first_token_ms >= 0)
            AND (retrieval_ms IS NULL OR retrieval_ms >= 0)
            AND (first_token_ms IS NULL OR response_time_ms IS NULL
                 OR first_token_ms <= response_time_ms)
        );
    END IF;
END
$$;

-- Account profile (RF-40 to RF-42, RS-15): administrators manage accounts,
-- technicians do everything else. Accounts created before the profile
-- existed become administrators; new rows default to the least privileged.
ALTER TABLE users ADD COLUMN IF NOT EXISTS role text;
UPDATE users SET role = 'administrator' WHERE role IS NULL;
ALTER TABLE users ALTER COLUMN role SET DEFAULT 'technician';
ALTER TABLE users ALTER COLUMN role SET NOT NULL;
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'users'::regclass
        AND conname = 'users_role_check') THEN
        ALTER TABLE users ADD CONSTRAINT users_role_check
            CHECK (role IN ('administrator', 'technician'));
    END IF;
END
$$;

-- Account data and validity (RF-48, RF-49). access_ends_on is the last day,
-- in UTC, on which the account may sign in; NULL means it does not expire.
ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name text;
UPDATE users SET full_name = split_part(email, '@', 1) WHERE full_name IS NULL;
ALTER TABLE users ALTER COLUMN full_name SET NOT NULL;
ALTER TABLE users ADD COLUMN IF NOT EXISTS registered_on date;
UPDATE users SET registered_on = (created_at AT TIME ZONE 'UTC')::date
WHERE registered_on IS NULL;
ALTER TABLE users ALTER COLUMN registered_on SET DEFAULT ((now() AT TIME ZONE 'UTC')::date);
ALTER TABLE users ALTER COLUMN registered_on SET NOT NULL;
ALTER TABLE users ADD COLUMN IF NOT EXISTS access_ends_on date;
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'users'::regclass
        AND conname = 'users_full_name_check') THEN
        ALTER TABLE users ADD CONSTRAINT users_full_name_check
            CHECK (length(btrim(full_name)) BETWEEN 1 AND 120);
    END IF;
    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'users'::regclass
        AND conname = 'users_access_period_check') THEN
        ALTER TABLE users ADD CONSTRAINT users_access_period_check
            CHECK (access_ends_on IS NULL OR access_ends_on >= registered_on);
    END IF;
END
$$;

-- Widget origins managed from the panel (RF-50). WIDGET_ALLOWED_ORIGINS stays
-- as the fixed list; these rows are added to it at runtime.
CREATE TABLE IF NOT EXISTS widget_origins (
    id uuid PRIMARY KEY,
    origin text NOT NULL,
    note text,
    created_by uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT widget_origins_origin_unique UNIQUE (origin),
    CONSTRAINT widget_origins_origin_check
        CHECK (origin ~ '^https?://[^/?#*[:space:]]+$' AND length(origin) <= 2048),
    CONSTRAINT widget_origins_note_check
        CHECK (note IS NULL OR length(btrim(note)) BETWEEN 1 AND 120)
);
CREATE INDEX IF NOT EXISTS widget_origins_created_by_idx ON widget_origins (created_by);

-- auth_sessions_user_family_idx (user_id, family_id) already serves lookups by
-- user_id, so the single-column index only cost writes.
DROP INDEX IF EXISTS auth_sessions_user_id_idx;

INSERT INTO schema_migrations (migration) VALUES ('001_bidachat_schema')
ON CONFLICT (migration) DO NOTHING;
\endif
COMMIT;
