"""Initial company infrastructure. All financial events are posted on insert."""
from alembic import op

revision = "0001_business_core"
down_revision = None
branch_labels = depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE app_user (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), email text UNIQUE NOT NULL,
      CHECK (email = lower(email))
    );
    CREATE TABLE user_credential (
      digest text PRIMARY KEY, user_id uuid NOT NULL REFERENCES app_user,
      expires_at timestamptz NOT NULL
    );
    CREATE TABLE organization (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL,
      owner_id uuid NOT NULL REFERENCES app_user
    );
    CREATE TABLE company (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organization,
      name text NOT NULL, timezone text NOT NULL DEFAULT 'Asia/Kolkata',
      locale text NOT NULL DEFAULT 'en-IN', UNIQUE(organization_id,name)
    );
    CREATE TABLE membership (
      company_id uuid NOT NULL REFERENCES company, user_id uuid NOT NULL REFERENCES app_user,
      role text NOT NULL CHECK(role IN ('Owner','Admin','Accountant','Sales','Inventory','Viewer')),
      PRIMARY KEY(company_id,user_id)
    );
    CREATE INDEX membership_user ON membership(user_id,company_id);
    CREATE TABLE fiscal_year (
      company_id uuid NOT NULL REFERENCES company, year integer NOT NULL CHECK(year BETWEEN 1900 AND 2200),
      locked boolean NOT NULL DEFAULT false, PRIMARY KEY(company_id,year)
    );
    CREATE TABLE doc_number (
      company_id uuid NOT NULL, year integer NOT NULL, kind text NOT NULL,
      last_number bigint NOT NULL CHECK(last_number > 0), PRIMARY KEY(company_id,year,kind),
      FOREIGN KEY(company_id,year) REFERENCES fiscal_year
    );
    CREATE TABLE audit_event (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, company_id uuid NOT NULL REFERENCES company,
      actor_id uuid NOT NULL REFERENCES app_user, action text NOT NULL, detail jsonb NOT NULL,
      occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
    );
    CREATE INDEX audit_company ON audit_event(company_id,id);
    CREATE TABLE posted_event (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), company_id uuid NOT NULL,
      year integer NOT NULL, posted_on date NOT NULL, kind text NOT NULL CHECK(kind IN ('journal','movement')),
      number bigint NOT NULL CHECK(number > 0), lines jsonb NOT NULL, reverses uuid,
      actor_id uuid NOT NULL REFERENCES app_user,
      CHECK (year=extract(year FROM posted_on - interval '3 months')),
      UNIQUE(company_id,id), UNIQUE(company_id,year,kind,number), UNIQUE(company_id,reverses),
      CHECK (id IS DISTINCT FROM reverses),
      FOREIGN KEY(company_id,year) REFERENCES fiscal_year,
      FOREIGN KEY(company_id,reverses) REFERENCES posted_event(company_id,id)
    );
    CREATE FUNCTION lh_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'Immutable record' USING ERRCODE='23514'; END $$;
    CREATE TRIGGER immutable_audit BEFORE DELETE OR UPDATE OR TRUNCATE ON audit_event
      FOR EACH STATEMENT EXECUTE FUNCTION lh_immutable();
    CREATE TRIGGER immutable_post BEFORE DELETE OR UPDATE OR TRUNCATE ON posted_event
      FOR EACH STATEMENT EXECUTE FUNCTION lh_immutable();
    CREATE FUNCTION lh_validate_post() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE item jsonb; amount numeric; total numeric := 0; original posted_event; idx integer := 0; closed boolean;
    BEGIN
      SELECT locked INTO STRICT closed FROM fiscal_year WHERE company_id=NEW.company_id AND year=NEW.year FOR SHARE;
      IF closed THEN RAISE EXCEPTION 'Period locked' USING ERRCODE='23514'; END IF;
      IF jsonb_typeof(NEW.lines) <> 'array' OR jsonb_array_length(NEW.lines)<1
         OR (NEW.kind='journal' AND jsonb_array_length(NEW.lines)<2) THEN
        RAISE EXCEPTION 'Invalid posting lines' USING ERRCODE='23514'; END IF;
      IF NEW.reverses IS NOT NULL THEN
        SELECT * INTO STRICT original FROM posted_event WHERE company_id=NEW.company_id AND id=NEW.reverses;
        IF original.kind<>NEW.kind OR jsonb_array_length(original.lines)<>jsonb_array_length(NEW.lines)
           OR original.posted_on>NEW.posted_on OR original.reverses IS NOT NULL THEN
          RAISE EXCEPTION 'Invalid reversal' USING ERRCODE='23514'; END IF;
      END IF;
      FOR item IN SELECT value FROM jsonb_array_elements(NEW.lines) LOOP
        amount := (item->>'value')::numeric;
        IF nullif(trim(item->>'reference'),'') IS NULL OR amount IS NULL OR amount=0
           OR abs(amount)>=1e16 OR amount<>round(amount, CASE WHEN NEW.kind='journal' THEN 2 ELSE 3 END) THEN
          RAISE EXCEPTION 'Invalid line' USING ERRCODE='23514'; END IF;
        IF NEW.reverses IS NOT NULL AND ((original.lines->idx->>'reference')<>item->>'reference'
            OR (original.lines->idx->>'value')::numeric<> -amount) THEN
          RAISE EXCEPTION 'Invalid reversing line' USING ERRCODE='23514'; END IF;
        total := total+amount; idx := idx+1;
      END LOOP;
      IF NEW.kind='journal' AND total<>0 THEN RAISE EXCEPTION 'Unbalanced journal' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER validate_post BEFORE INSERT ON posted_event FOR EACH ROW EXECUTE FUNCTION lh_validate_post();
    """)


def downgrade():
    op.execute("""DROP TABLE posted_event,audit_event,doc_number,fiscal_year,membership,company,organization,user_credential,app_user;
                  DROP FUNCTION lh_validate_post(),lh_immutable();""")
