from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean, MetaData
from sqlalchemy.orm import sessionmaker, relationship, declarative_base
from sqlalchemy.sql import func
from core.config import settings
from core.logging import logger
import json
from typing import Dict, Any


# Create engine and session
engine = create_engine(settings.DB_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create metadata and base
metadata = MetaData()
Base = declarative_base(metadata=metadata)


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class Player(Base):
    """Player model for storing player information."""
    __tablename__ = "players"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    position = Column(String, nullable=False, index=True)
    team = Column(String, nullable=True, index=True)
    sleeper_id = Column(String, unique=True, index=True)
    espn_id = Column(String, nullable=True, index=True)
    yahoo_id = Column(String, nullable=True, index=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def get_metadata(self) -> Dict[str, Any]:
        if self.metadata_json:
            return json.loads(self.metadata_json)
        return {}
    
    def set_metadata(self, value: Dict[str, Any]):
        self.metadata_json = json.dumps(value)


class League(Base):
    """League model for storing league information."""
    __tablename__ = "leagues"
    
    id = Column(Integer, primary_key=True, index=True)
    host = Column(String, nullable=False)
    league_id = Column(String, unique=True, nullable=False, index=True)
    season = Column(Integer, nullable=False, index=True)
    name = Column(String, nullable=False)
    scoring_settings_json = Column(Text, nullable=True)
    roster_positions_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def get_scoring_settings(self) -> Dict[str, Any]:
        if self.scoring_settings_json:
            return json.loads(self.scoring_settings_json)
        return {}
    
    def set_scoring_settings(self, value: Dict[str, Any]):
        self.scoring_settings_json = json.dumps(value)
    
    def get_roster_positions(self) -> Dict[str, Any]:
        if self.roster_positions_json:
            return json.loads(self.roster_positions_json)
        return {}
    
    def set_roster_positions(self, value: Dict[str, Any]):
        self.roster_positions_json = json.dumps(value)


class Roster(Base):
    """Roster model for storing team roster information."""
    __tablename__ = "rosters"
    
    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(String, ForeignKey("leagues.league_id"), nullable=False, index=True)
    roster_id = Column(String, nullable=False, index=True)
    team_name = Column(String, nullable=False)
    owner_user_id = Column(String, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class RosterPlayer(Base):
    """RosterPlayer model for storing player roster assignments."""
    __tablename__ = "roster_players"
    
    id = Column(Integer, primary_key=True, index=True)
    roster_id = Column(String, ForeignKey("rosters.roster_id"), nullable=False, index=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    week = Column(Integer, nullable=False, index=True)
    status = Column(String, nullable=False, index=True)  # starter/bench/IR
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class WeeklyStats(Base):
    """WeeklyStats model for storing player weekly statistics."""
    __tablename__ = "weekly_stats"
    
    id = Column(Integer, primary_key=True, index=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    week = Column(Integer, nullable=False, index=True)
    season = Column(Integer, nullable=False, index=True)
    stats_json = Column(Text, nullable=True)
    fantasy_points = Column(Float, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def get_stats(self) -> Dict[str, Any]:
        if self.stats_json:
            return json.loads(self.stats_json)
        return {}
    
    def set_stats(self, value: Dict[str, Any]):
        self.stats_json = json.dumps(value)


class ProjectionsWeekly(Base):
    """ProjectionsWeekly model for storing player weekly projections."""
    __tablename__ = "projections_weekly"
    
    id = Column(Integer, primary_key=True, index=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    week = Column(Integer, nullable=False, index=True)
    season = Column(Integer, nullable=False, index=True)
    mean = Column(Float, nullable=False)
    p10 = Column(Float, nullable=False)
    p50 = Column(Float, nullable=False)
    p90 = Column(Float, nullable=False)
    model_tag = Column(String, nullable=False, default="rolling_avg")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class Transactions(Base):
    """Transactions model for storing league transactions."""
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(String, ForeignKey("leagues.league_id"), nullable=False, index=True)
    week = Column(Integer, nullable=False, index=True)
    type = Column(String, nullable=False, index=True)  # add, drop, trade, etc.
    payload_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def get_payload(self) -> Dict[str, Any]:
        if self.payload_json:
            return json.loads(self.payload_json)
        return {}
    
    def set_payload(self, value: Dict[str, Any]):
        self.payload_json = json.dumps(value)


def init_db():
    """Initialize database tables."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
        raise
