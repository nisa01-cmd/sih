from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from db_config import SessionLocal, engine, Base
from models import Profile, Measurement
import xarray as xr
import pandas as pd

# Create tables (if they don't exist)
Base.metadata.create_all(bind=engine)

app = FastAPI()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Load data into DB ---
# --- Load data into DB (optimized) ---
@app.post("/load-data")
def load_data(db: Session = Depends(get_db)):
    try:
        # Open NetCDF dataset
        ds = xr.open_dataset("data/D20250618_prof_0.nc")

        # Debugging info
        print("Dataset dims:", ds.dims)
        print("Dataset variables:", list(ds.variables.keys()))

        # Convert Julian dates to datetime
        time_values = pd.to_datetime(ds["JULD"].values, origin=pd.Timestamp("1950-01-01"), unit="D")

        profiles_to_add = []
        measurements_to_add = []

        num_profiles = ds.dims["N_PROF"]

        for i in range(num_profiles):
            # Create Profile object
            profile = Profile(
                platform_number=str(ds["PLATFORM_NUMBER"].values[i]),
                cycle_number=int(ds["CYCLE_NUMBER"].values[i]),
                latitude=float(ds["LATITUDE"].values[i]),
                longitude=float(ds["LONGITUDE"].values[i]),
                juld=time_values[i].to_pydatetime(),
                project_name=str(ds["PROJECT_NAME"].values[i]),
                pi_name=str(ds["PI_NAME"].values[i]),
                data_mode=str(ds["DATA_MODE"].values[i]),
            )
            db.add(profile)
            db.flush()  # ensures profile_id is available

            n_levels = int(ds["N_LEVELS"].values[i])  # Number of levels in this profile

            for lvl in range(n_levels):
                m = Measurement(
                    profile_id=profile.profile_id,
                    level_index=lvl,
                    pres=float(ds["PRES"].values[i, lvl]) if not pd.isna(ds["PRES"].values[i, lvl]) else None,
                    temp=float(ds["TEMP"].values[i, lvl]) if not pd.isna(ds["TEMP"].values[i, lvl]) else None,
                    psal=float(ds["PSAL"].values[i, lvl]) if not pd.isna(ds["PSAL"].values[i, lvl]) else None,
                    pres_qc=str(ds["PRES_QC"].values[i, lvl]) if "PRES_QC" in ds and not pd.isna(ds["PRES_QC"].values[i, lvl]) else None,
                    temp_qc=str(ds["TEMP_QC"].values[i, lvl]) if "TEMP_QC" in ds and not pd.isna(ds["TEMP_QC"].values[i, lvl]) else None,
                    psal_qc=str(ds["PSAL_QC"].values[i, lvl]) if "PSAL_QC" in ds and not pd.isna(ds["PSAL_QC"].values[i, lvl]) else None,
                    pres_adjusted=float(ds["PRES_ADJUSTED"].values[i, lvl]) if "PRES_ADJUSTED" in ds and not pd.isna(ds["PRES_ADJUSTED"].values[i, lvl]) else None,
                    temp_adjusted=float(ds["TEMP_ADJUSTED"].values[i, lvl]) if "TEMP_ADJUSTED" in ds and not pd.isna(ds["TEMP_ADJUSTED"].values[i, lvl]) else None,
                    psal_adjusted=float(ds["PSAL_ADJUSTED"].values[i, lvl]) if "PSAL_ADJUSTED" in ds and not pd.isna(ds["PSAL_ADJUSTED"].values[i, lvl]) else None,
                )
                measurements_to_add.append(m)

        # Bulk save measurements (faster than adding one by one)
        db.bulk_save_objects(measurements_to_add)
        db.commit()

        return {"message": f"NetCDF data loaded successfully! Profiles: {num_profiles}, Measurements: {len(measurements_to_add)}"}

    except Exception as e:
        db.rollback()
        return {"error": str(e)}

# --- Fetch profiles ---
@app.get("/profiles")
def get_profiles(limit: int = 10, db: Session = Depends(get_db)):
    profiles = db.query(Profile).limit(limit).all()
    return profiles


# --- Fetch measurements for a profile ---
@app.get("/measurements/{profile_id}")
def get_measurements(profile_id: int, limit: int = 20, db: Session = Depends(get_db)):
    measurements = db.query(Measurement).filter(Measurement.profile_id == profile_id).limit(limit).all()
    return measurements
