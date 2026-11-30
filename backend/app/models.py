from datetime import datetime

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import CheckConstraint, DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Parcelle(Base):
    __tablename__ = "parcelles"
    __table_args__ = (
        CheckConstraint("surface_m2 > 0", name="ck_parcelles_surface_m2_positive"),
        CheckConstraint("ST_IsValid(geom)", name="ck_parcelles_geom_valid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code_cadastral: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    type_zone: Mapped[str] = mapped_column(String(64), nullable=False)
    geom: Mapped[WKBElement] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=True),
        nullable=False,
    )
    surface_m2: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
