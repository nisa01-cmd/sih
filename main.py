from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from db_config import SessionLocal, engine, Base
from models import Profile, Measurement
import xarray as xr
import pandas as pd
import traceback
from fastapi import HTTPException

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
        ds = xr.open_dataset("data/D20250618_prof_0.nc")

        print("Dataset dims:", ds.dims)
        print("Dataset variables:", list(ds.variables.keys()))

        # ✅ Safe datetime conversion (microsecond precision)
        time_values = (
            pd.to_datetime(ds["JULD"].values, errors="coerce")
            .round("us")
        )

        num_profiles = ds.dims["N_PROF"]
        profiles_to_add = []
        measurements_to_add = []

        # ---- Build profiles first ----
        for i in range(num_profiles):
            p = Profile(
                platform_number=str(ds["PLATFORM_NUMBER"].values[i]),
                cycle_number=int(ds["CYCLE_NUMBER"].values[i]),
                latitude=float(ds["LATITUDE"].values[i]),
                longitude=float(ds["LONGITUDE"].values[i]),
                juld=time_values[i].to_pydatetime() if pd.notna(time_values[i]) else None,
                project_name=str(ds["PROJECT_NAME"].values[i]),
                pi_name=str(ds["PI_NAME"].values[i]),
                data_mode=str(ds["DATA_MODE"].values[i]),
            )
            profiles_to_add.append(p)

        # ✅ Bulk insert all profiles in one go
        db.add_all(profiles_to_add)
        db.commit()

        # ✅ Refresh IDs so they can be used for measurements
        for p in profiles_to_add:
            db.refresh(p)

        # ---- Build measurements ----
        for i, profile in enumerate(profiles_to_add):
            n_levels = int(ds["N_LEVELS"].values[i])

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

        # ✅ Bulk insert measurements
        db.bulk_save_objects(measurements_to_add)
        db.commit()

        return {
            "message": f"NetCDF data loaded successfully! Profiles: {num_profiles}, Measurements: {len(measurements_to_add)}"
        }

    except Exception as e:
        db.rollback()
        print("ERROR in load_data:", e)
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error in load_data: {str(e)}")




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
