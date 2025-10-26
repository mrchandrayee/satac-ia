"""
Customer Segmentation Service for SATAC-IA System
Implements behavioral profiling and customer analytics
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import text

logger = logging.getLogger(__name__)

class CustomerSegmentationService:
    """Service for customer behavioral analysis and segmentation"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
        
    async def generate_customer_segments(self) -> Dict[str, Any]:
        """
        Segment customers into behavioral profiles based on consumption patterns
        
        Returns:
            Dictionary containing customer segments and analytics
        """
        try:
            # Get customer consumption data
            customer_data = await self._get_customer_consumption_data()
            
            if not customer_data:
                return {
                    "segments": [],
                    "total_customers": 0,
                    "error": "No customer data available"
                }
            
            # Perform segmentation analysis
            segments = await self._perform_segmentation(customer_data)
            
            # Generate behavioral patterns
            patterns = await self._analyze_behavior_patterns(customer_data)
            
            return {
                "segments": segments,
                "behavior_patterns": patterns,
                "total_customers": len(customer_data),
                "generated_at": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Customer segmentation failed: {str(e)}")
            return {
                "segments": [],
                "behavior_patterns": [],
                "total_customers": 0,
                "error": f"Segmentation error: {str(e)}"
            }
    
    async def _get_customer_consumption_data(self) -> List[Dict]:
        """Retrieve customer consumption data for segmentation"""
        try:
            query = """
            SELECT 
                c.id as customer_id,
                c.name,
                c.customer_type,
                c.connection_type,
                AVG(mr.active_energy) as avg_consumption,
                MAX(mr.active_energy) as peak_consumption,
                MIN(mr.active_energy) as min_consumption,
                STDDEV(mr.active_energy) as consumption_variance,
                COUNT(mr.id) as reading_count,
                EXTRACT(HOUR FROM mr.timestamp) as hour_of_day
            FROM customers c
            JOIN meters m ON c.id = m.customer_id
            JOIN meter_readings mr ON m.id = mr.meter_id
            WHERE mr.timestamp >= NOW() - INTERVAL '30 days'
            GROUP BY c.id, c.name, c.customer_type, c.connection_type, EXTRACT(HOUR FROM mr.timestamp)
            """
            
            result = self.db.execute(text(query))
            
            customer_data = {}
            for row in result:
                customer_id = row.customer_id
                if customer_id not in customer_data:
                    customer_data[customer_id] = {
                        "customer_id": customer_id,
                        "name": row.name,
                        "customer_type": row.customer_type,
                        "connection_type": row.connection_type,
                        "hourly_consumption": {},
                        "avg_consumption": 0,
                        "peak_consumption": 0,
                        "consumption_variance": 0,
                        "reading_count": 0
                    }
                
                # Aggregate hourly patterns
                hour = int(row.hour_of_day)
                customer_data[customer_id]["hourly_consumption"][hour] = float(row.avg_consumption or 0)
                customer_data[customer_id]["avg_consumption"] = float(row.avg_consumption or 0)
                customer_data[customer_id]["peak_consumption"] = max(
                    customer_data[customer_id]["peak_consumption"],
                    float(row.peak_consumption or 0)
                )
                customer_data[customer_id]["consumption_variance"] = float(row.consumption_variance or 0)
                customer_data[customer_id]["reading_count"] += int(row.reading_count)
            
            return list(customer_data.values())
            
        except Exception as e:
            logger.error(f"Failed to retrieve customer data: {str(e)}")
            return []
    
    async def _perform_segmentation(self, customer_data: List[Dict]) -> List[Dict]:
        """Perform customer segmentation based on consumption patterns"""
        try:
            if not customer_data:
                return []
            
            # Convert to DataFrame for analysis
            df = pd.DataFrame(customer_data)
            
            # Define segmentation criteria
            segments = []
            
            # High Consumption Segment
            high_consumers = df[df['avg_consumption'] > df['avg_consumption'].quantile(0.8)]
            segments.append({
                "id": "high_consumption",
                "name": "High Consumption Users",
                "description": "Customers with consumption in top 20%",
                "customer_count": len(high_consumers),
                "avg_consumption": float(high_consumers['avg_consumption'].mean()) if len(high_consumers) > 0 else 0,
                "characteristics": [
                    "High energy usage",
                    "Potential commercial/industrial users",
                    "Priority for efficiency programs"
                ],
                "customers": high_consumers['customer_id'].tolist() if len(high_consumers) > 0 else []
            })
            
            # Regular Consumption Segment
            regular_consumers = df[
                (df['avg_consumption'] >= df['avg_consumption'].quantile(0.2)) &
                (df['avg_consumption'] <= df['avg_consumption'].quantile(0.8))
            ]
            segments.append({
                "id": "regular_consumption",
                "name": "Regular Consumption Users",
                "description": "Customers with typical consumption patterns",
                "customer_count": len(regular_consumers),
                "avg_consumption": float(regular_consumers['avg_consumption'].mean()) if len(regular_consumers) > 0 else 0,
                "characteristics": [
                    "Standard residential usage",
                    "Predictable consumption patterns",
                    "Target for engagement programs"
                ],
                "customers": regular_consumers['customer_id'].tolist() if len(regular_consumers) > 0 else []
            })
            
            # Low Consumption Segment
            low_consumers = df[df['avg_consumption'] < df['avg_consumption'].quantile(0.2)]
            segments.append({
                "id": "low_consumption",
                "name": "Low Consumption Users",
                "description": "Customers with consumption in bottom 20%",
                "customer_count": len(low_consumers),
                "avg_consumption": float(low_consumers['avg_consumption'].mean()) if len(low_consumers) > 0 else 0,
                "characteristics": [
                    "Minimal energy usage",
                    "Potential vacant properties",
                    "Monitor for service issues"
                ],
                "customers": low_consumers['customer_id'].tolist() if len(low_consumers) > 0 else []
            })
            
            # Variable Consumption Segment (high variance)
            variable_consumers = df[df['consumption_variance'] > df['consumption_variance'].quantile(0.75)]
            segments.append({
                "id": "variable_consumption",
                "name": "Variable Consumption Users",
                "description": "Customers with highly variable usage patterns",
                "customer_count": len(variable_consumers),
                "avg_consumption": float(variable_consumers['avg_consumption'].mean()) if len(variable_consumers) > 0 else 0,
                "characteristics": [
                    "Irregular usage patterns",
                    "Potential seasonal businesses",
                    "Monitor for anomalies"
                ],
                "customers": variable_consumers['customer_id'].tolist() if len(variable_consumers) > 0 else []
            })
            
            return segments
            
        except Exception as e:
            logger.error(f"Segmentation analysis failed: {str(e)}")
            return []
    
    async def _analyze_behavior_patterns(self, customer_data: List[Dict]) -> List[Dict]:
        """Analyze customer behavior patterns"""
        try:
            patterns = []
            
            if not customer_data:
                return patterns
            
            # Peak hour analysis
            peak_hours = {}
            for customer in customer_data:
                hourly = customer.get("hourly_consumption", {})
                if hourly:
                    peak_hour = max(hourly.keys(), key=lambda h: hourly.get(h, 0))
                    peak_hours[peak_hour] = peak_hours.get(peak_hour, 0) + 1
            
            if peak_hours:
                most_common_peak = max(peak_hours.keys(), key=lambda h: peak_hours[h])
                patterns.append({
                    "pattern": f"Peak Usage at {most_common_peak}:00",
                    "frequency": peak_hours[most_common_peak],
                    "percentage": round((peak_hours[most_common_peak] / len(customer_data)) * 100, 1),
                    "description": f"Most customers peak at hour {most_common_peak}"
                })
            
            # Customer type distribution
            type_distribution = {}
            for customer in customer_data:
                ctype = customer.get("customer_type", "unknown")
                type_distribution[ctype] = type_distribution.get(ctype, 0) + 1
            
            for ctype, count in type_distribution.items():
                patterns.append({
                    "pattern": f"{ctype.title()} Customer Type",
                    "frequency": count,
                    "percentage": round((count / len(customer_data)) * 100, 1),
                    "description": f"Customers classified as {ctype}"
                })
            
            # Consumption variance patterns
            high_variance_count = sum(1 for c in customer_data if c.get("consumption_variance", 0) > 50)
            if high_variance_count > 0:
                patterns.append({
                    "pattern": "High Consumption Variability",
                    "frequency": high_variance_count,
                    "percentage": round((high_variance_count / len(customer_data)) * 100, 1),
                    "description": "Customers with highly variable consumption patterns"
                })
            
            return patterns
            
        except Exception as e:
            logger.error(f"Behavior pattern analysis failed: {str(e)}")
            return []
    
    async def get_customer_profile(self, customer_id: str) -> Dict[str, Any]:
        """Get detailed profile for a specific customer"""
        try:
            query = """
            SELECT 
                c.id, c.name, c.customer_type, c.connection_type,
                AVG(mr.active_energy) as avg_consumption,
                MAX(mr.active_energy) as peak_consumption,
                MIN(mr.active_energy) as min_consumption,
                COUNT(mr.id) as total_readings,
                DATE_TRUNC('day', mr.timestamp) as reading_date,
                EXTRACT(HOUR FROM mr.timestamp) as hour_of_day,
                SUM(mr.active_energy) as hourly_total
            FROM customers c
            JOIN meters m ON c.id = m.customer_id
            JOIN meter_readings mr ON m.id = mr.meter_id
            WHERE c.id = :customer_id
            AND mr.timestamp >= NOW() - INTERVAL '30 days'
            GROUP BY c.id, c.name, c.customer_type, c.connection_type, 
                     DATE_TRUNC('day', mr.timestamp), EXTRACT(HOUR FROM mr.timestamp)
            ORDER BY reading_date, hour_of_day
            """
            
            result = self.db.execute(text(query), {"customer_id": customer_id})
            
            profile_data = {
                "customer_id": customer_id,
                "daily_patterns": {},
                "hourly_patterns": {},
                "statistics": {}
            }
            
            consumptions = []
            for row in result:
                if not profile_data.get("name"):
                    profile_data.update({
                        "name": row.name,
                        "customer_type": row.customer_type,
                        "connection_type": row.connection_type
                    })
                
                date_str = row.reading_date.isoformat()
                hour = int(row.hour_of_day)
                consumption = float(row.hourly_total or 0)
                
                consumptions.append(consumption)
                
                # Daily patterns
                if date_str not in profile_data["daily_patterns"]:
                    profile_data["daily_patterns"][date_str] = 0
                profile_data["daily_patterns"][date_str] += consumption
                
                # Hourly patterns
                if hour not in profile_data["hourly_patterns"]:
                    profile_data["hourly_patterns"][hour] = []
                profile_data["hourly_patterns"][hour].append(consumption)
            
            # Calculate statistics
            if consumptions:
                profile_data["statistics"] = {
                    "avg_consumption": round(np.mean(consumptions), 2),
                    "peak_consumption": round(np.max(consumptions), 2),
                    "min_consumption": round(np.min(consumptions), 2),
                    "consumption_variance": round(np.var(consumptions), 2),
                    "total_readings": len(consumptions)
                }
                
                # Average hourly patterns
                for hour in profile_data["hourly_patterns"]:
                    profile_data["hourly_patterns"][hour] = round(
                        np.mean(profile_data["hourly_patterns"][hour]), 2
                    )
            
            return profile_data
            
        except Exception as e:
            logger.error(f"Customer profile generation failed: {str(e)}")
            return {"error": f"Profile error: {str(e)}"}