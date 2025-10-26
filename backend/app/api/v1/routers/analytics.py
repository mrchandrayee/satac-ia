"""
Analytics API Router for SATAC-IA System
Provides endpoints for load forecasting, customer segmentation, and KPI dashboards
"""

from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.postgres import get_db
from app.services.analytics.load_forecasting import LoadForecastingService
from app.services.analytics.customer_segmentation import CustomerSegmentationService
from app.services.analytics.kpi_dashboard import KPIDashboardService

router = APIRouter(prefix="/analytics", tags=["analytics"])

@router.get("/load-forecast")
async def get_load_forecast(
    forecast_horizon: int = Query(24, description="Forecast horizon in hours"),
    zone_id: Optional[str] = Query(None, description="Zone ID for localized forecasting"),
    db: Session = Depends(get_db)
):
    """
    Generate load forecasting with 90% accuracy target
    
    - **forecast_horizon**: Number of hours to forecast ahead (default: 24)
    - **zone_id**: Optional zone filter for localized forecasting
    """
    try:
        service = LoadForecastingService(db)
        forecast_data = await service.generate_load_forecast(
            forecast_horizon=forecast_horizon,
            zone_id=zone_id
        )
        
        if "error" in forecast_data:
            raise HTTPException(status_code=400, detail=forecast_data["error"])
        
        return {
            "status": "success",
            "data": forecast_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Load forecasting failed: {str(e)}")

@router.get("/consumption-trends")
async def get_consumption_trends(
    days: int = Query(30, description="Number of days for trend analysis"),
    db: Session = Depends(get_db)
):
    """
    Get consumption trends for the specified period
    
    - **days**: Number of days to analyze (default: 30)
    """
    try:
        service = LoadForecastingService(db)
        trends_data = await service.get_consumption_trends(days=days)
        
        return {
            "status": "success",
            "data": trends_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Trend analysis failed: {str(e)}")

@router.get("/customer-segmentation")
async def get_customer_segmentation(db: Session = Depends(get_db)):
    """
    Get customer segmentation based on behavioral profiles
    
    Returns customer segments and behavior patterns for analytics
    """
    try:
        service = CustomerSegmentationService(db)
        segmentation_data = await service.generate_customer_segments()
        
        if "error" in segmentation_data:
            raise HTTPException(status_code=400, detail=segmentation_data["error"])
        
        return {
            "status": "success",
            "data": segmentation_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Customer segmentation failed: {str(e)}")

@router.get("/customer-profile/{customer_id}")
async def get_customer_profile(
    customer_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed profile for a specific customer
    
    - **customer_id**: Customer ID for profile generation
    """
    try:
        service = CustomerSegmentationService(db)
        profile_data = await service.get_customer_profile(customer_id)
        
        if "error" in profile_data:
            raise HTTPException(status_code=404, detail=profile_data["error"])
        
        return {
            "status": "success",
            "data": profile_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Customer profile generation failed: {str(e)}")

@router.get("/kpi-report")
async def get_kpi_report(
    report_date: Optional[str] = Query(None, description="Report date (YYYY-MM-DD), defaults to yesterday"),
    db: Session = Depends(get_db)
):
    """
    Generate automated daily KPI report
    
    - **report_date**: Date for the report in YYYY-MM-DD format (defaults to yesterday)
    """
    try:
        # Parse report date
        if report_date:
            try:
                parsed_date = datetime.strptime(report_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
        else:
            parsed_date = datetime.utcnow() - timedelta(days=1)
        
        service = KPIDashboardService(db)
        kpi_data = await service.generate_daily_kpi_report(parsed_date)
        
        if "error" in kpi_data:
            raise HTTPException(status_code=400, detail=kpi_data["error"])
        
        return {
            "status": "success",
            "data": kpi_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KPI report generation failed: {str(e)}")

@router.get("/dashboard")
async def get_interactive_dashboard(
    time_range: str = Query("24h", description="Time range: 24h, 7d, or 30d"),
    db: Session = Depends(get_db)
):
    """
    Get interactive dashboard data with drill-down capabilities
    
    - **time_range**: Time range for data (24h, 7d, 30d)
    """
    try:
        if time_range not in ["24h", "7d", "30d"]:
            raise HTTPException(status_code=400, detail="Invalid time range. Use 24h, 7d, or 30d")
        
        service = KPIDashboardService(db)
        dashboard_data = await service.get_interactive_dashboard_data(time_range)
        
        if "error" in dashboard_data:
            raise HTTPException(status_code=400, detail=dashboard_data["error"])
        
        return {
            "status": "success",
            "data": dashboard_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dashboard data generation failed: {str(e)}")

@router.get("/network-analytics")
async def get_network_analytics(
    time_range: str = Query("24h", description="Time range: 24h, 7d, or 30d"),
    db: Session = Depends(get_db)
):
    """
    Get network analytics data
    
    - **time_range**: Time range for analysis (24h, 7d, 30d)
    """
    try:
        if time_range not in ["24h", "7d", "30d"]:
            raise HTTPException(status_code=400, detail="Invalid time range. Use 24h, 7d, or 30d")
        
        # Parse time range
        if time_range == "24h":
            start_time = datetime.utcnow() - timedelta(hours=24)
        elif time_range == "7d":
            start_time = datetime.utcnow() - timedelta(days=7)
        else:  # 30d
            start_time = datetime.utcnow() - timedelta(days=30)
        
        service = KPIDashboardService(db)
        
        # Get current date for KPI calculation
        current_date = datetime.utcnow() - timedelta(days=1)
        network_kpis = await service._get_network_kpis(current_date)
        
        return {
            "status": "success",
            "data": {
                "time_range": time_range,
                "network_kpis": network_kpis,
                "data_from": start_time.isoformat(),
                "data_to": datetime.utcnow().isoformat()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Network analytics failed: {str(e)}")

@router.get("/consumption-analytics")
async def get_consumption_analytics(
    time_range: str = Query("24h", description="Time range: 24h, 7d, or 30d"),
    db: Session = Depends(get_db)
):
    """
    Get consumption analytics data
    
    - **time_range**: Time range for analysis (24h, 7d, 30d)
    """
    try:
        if time_range not in ["24h", "7d", "30d"]:
            raise HTTPException(status_code=400, detail="Invalid time range. Use 24h, 7d, or 30d")
        
        # Parse time range
        if time_range == "24h":
            start_time = datetime.utcnow() - timedelta(hours=24)
        elif time_range == "7d":
            start_time = datetime.utcnow() - timedelta(days=7)
        else:  # 30d
            start_time = datetime.utcnow() - timedelta(days=30)
        
        service = KPIDashboardService(db)
        
        # Get current date for KPI calculation
        current_date = datetime.utcnow() - timedelta(days=1)
        consumption_kpis = await service._get_consumption_kpis(current_date)
        
        return {
            "status": "success",
            "data": {
                "time_range": time_range,
                "consumption_kpis": consumption_kpis,
                "data_from": start_time.isoformat(),
                "data_to": datetime.utcnow().isoformat()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Consumption analytics failed: {str(e)}")