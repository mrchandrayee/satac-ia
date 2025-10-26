"""Create user authentication tables migration."""

from sqlalchemy import create_engine, MetaData
from app.core.config import settings
from app.models.user import Base, User, UserSession, MFAToken

def create_user_tables():
    """Create user authentication tables."""
    engine = create_engine(settings.database_url)
    
    # Create all user-related tables
    Base.metadata.create_all(bind=engine, tables=[
        User.__table__,
        UserSession.__table__,
        MFAToken.__table__
    ])
    
    print("User authentication tables created successfully")

if __name__ == "__main__":
    create_user_tables()