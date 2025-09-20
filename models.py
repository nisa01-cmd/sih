from sqlalchemy import Column, Integer, String, Float, ForeignKey, TIMESTAMP
from sqlalchemy.orm import relationship
from db_config import Base

class Profile(Base):
    __tablename__ = "profiles"

    profile_id = Column(Integer, primary_key=True, index=True)
    platform_number = Column(String(50))
    cycle_number = Column(Integer)
    latitude = Column(Float)
    longitude = Column(Float)
    juld = Column(TIMESTAMP)
    project_name = Column(String)
    pi_name = Column(String)
    data_mode = Column(String(5))

    # relationship to measurements
    measurements = relationship("Measurement", back_populates="profile", cascade="all, delete")


class Measurement(Base):
    __tablename__ = "measurements"

    measurement_id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("profiles.profile_id", ondelete="CASCADE"))
    level_index = Column(Integer)

    pres = Column(Float)
    temp = Column(Float)
    psal = Column(Float)

    pres_qc = Column(String(5))
    temp_qc = Column(String(5))
    psal_qc = Column(String(5))

    pres_adjusted = Column(Float)
    temp_adjusted = Column(Float)
    psal_adjusted = Column(Float)

    profile = relationship("Profile", back_populates="measurements")
