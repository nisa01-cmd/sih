from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Update credentials
DATABASE_URL = "postgresql+psycopg2://sihuser:bhargavi@localhost:5432/sih2025db"

engine = create_engine(DATABASE_URL, echo=True)  # echo=True = logs SQL

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
