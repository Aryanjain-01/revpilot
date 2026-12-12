"""Company master records and tenant-qualified relationships."""

from alembic import op

revision = "0002_business_masters"
down_revision = "0001_business_core"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE business_master (
            company_id uuid NOT NULL REFERENCES company,
            kind text NOT NULL CHECK (kind IN ('customers','suppliers','products','services','categories',
                'brands','units','conversions','warehouses','locations','taxes','accounts')),
            code varchar(64) NOT NULL, name varchar(160) NOT NULL,
            fields jsonb NOT NULL CHECK (jsonb_typeof(fields)='object'),
            archived boolean NOT NULL DEFAULT false,
            PRIMARY KEY(company_id,kind,code)
        );
        CREATE INDEX master_by_name ON business_master(company_id,kind,name,code);
        CREATE TABLE master_link (
            company_id uuid NOT NULL, kind text NOT NULL, code varchar(64) NOT NULL,
            field text NOT NULL, target_kind text NOT NULL, target_code varchar(64) NOT NULL,
            PRIMARY KEY(company_id,kind,code,field),
            FOREIGN KEY(company_id,kind,code) REFERENCES business_master,
            FOREIGN KEY(company_id,target_kind,target_code) REFERENCES business_master
        );
        CREATE INDEX master_used_by ON master_link(company_id,target_kind,target_code);
        CREATE UNIQUE INDEX unique_item_sku ON business_master(company_id,upper(fields->>'sku'))
            WHERE kind IN ('products','services') AND fields ? 'sku';
        CREATE UNIQUE INDEX unique_conversion ON business_master(company_id,(fields->>'from_unit'),(fields->>'to_unit'))
            WHERE kind='conversions';
    """)


def downgrade():
    op.execute("DROP TABLE master_link, business_master")
