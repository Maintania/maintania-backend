from sqlalchemy import Column, Integer, String, Text, Boolean
from database import Base

class Repository(Base):

    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True, index=True)
    github_id = Column(Integer, unique=True)
    name = Column(String)
    owner = Column(String)
    private = Column(Boolean, default=False)


class Issue(Base):

    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)
    github_id = Column(Integer, unique=True)

    owner = Column(String)
    repo = Column(String)

    number = Column(Integer)
    title = Column(String)
    body = Column(Text)
    state = Column(String)

    embedding = Column(Text)  # for AI later
