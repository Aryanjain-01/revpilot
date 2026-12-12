"""Issue a temporary user credential; run only from a trusted operator terminal."""
import argparse
from .auth import issue
from .db import engine
from sqlalchemy.orm import Session

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    args = parser.parse_args()
    with Session(engine()) as db, db.begin():
        token = issue(db, args.email.strip())
    print(token)
