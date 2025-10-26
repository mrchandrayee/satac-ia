"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface ForecastData {
  timestamp: string;
  predicted: number;
  confidence_lower: number;
  confidence_upper: number;
  confidence: number;
}

interface LoadForecastData {
  forecast: ForecastData[];
  accuracy: {
    accuracy: number;
    mae: number;
    rmse: number;
    mape?: number;
  };
  generated_at: string;
  horizon_hours: number;
  zone_id?: string;
}

interface LoadForecastChartProps {
  zoneId?: string;
  forecastHorizon?: number;
}

export default function LoadForecastChart({ zoneId, forecastHorizon = 24 }: LoadForecastChartProps) {
  const [forecastData, setForecastData] = useState<LoadForecastData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadForecastData();
  }, [zoneId, forecastHorizon]);

  const loadForecastData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await apiClient.getLoadForecast(forecastHorizon, zoneId);
      
      if (response.error) {
        setError(response.error);
      } else {
        setForecastData(response.data as LoadForecastData);
      }
    } catch (err) {
      setError('Failed to load forecast data');
      console.error('Load forecast error:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatTimestamp = (timestamp: string) => {
    return new Date(timestamp).toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getMaxValue = () => {
    if (!forecastData?.forecast) return 100;
    return Math.max(...forecastData.forecast.map(d => d.confidence_upper)) * 1.1;
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-1/4 mb-4"></div>
          <div className="h-64 bg-gray-200 rounded"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Load Forecasting</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Forecast</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadForecastData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!forecastData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Load Forecasting</h3>
        <div className="text-center py-8 text-gray-500">
          No forecast data available
        </div>
      </div>
    );
  }

  const maxValue = getMaxValue();

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex justify-between items-start mb-6">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Load Forecasting</h3>
          <p className="text-sm text-gray-600">
            {forecastHorizon}-hour forecast with {(forecastData.accuracy.accuracy * 100).toFixed(1)}% accuracy
          </p>
        </div>
        <div className="text-right">
          <div className="text-sm text-gray-500">Generated</div>
          <div className="text-sm font-medium">
            {formatTimestamp(forecastData.generated_at)}
          </div>
        </div>
      </div>

      {/* Accuracy Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="text-center">
          <div className="text-2xl font-bold text-green-600">
            {(forecastData.accuracy.accuracy * 100).toFixed(1)}%
          </div>
          <div className="text-xs text-gray-500">Accuracy</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-blue-600">
            {forecastData.accuracy.mae.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">MAE</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-purple-600">
            {forecastData.accuracy.rmse.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">RMSE</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-orange-600">
            {forecastData.accuracy.mape?.toFixed(1) || 'N/A'}%
          </div>
          <div className="text-xs text-gray-500">MAPE</div>
        </div>
      </div>

      {/* Forecast Chart */}
      <div className="relative h-64 border rounded-lg bg-gray-50 p-4">
        <svg width="100%" height="100%" className="overflow-visible">
          {/* Grid lines */}
          {[0, 0.25, 0.5, 0.75, 1].map((ratio) => (
            <g key={ratio}>
              <line
                x1="0"
                y1={`${ratio * 100}%`}
                x2="100%"
                y2={`${ratio * 100}%`}
                stroke="#e5e7eb"
                strokeWidth="1"
              />
              <text
                x="0"
                y={`${ratio * 100}%`}
                dy="-4"
                fontSize="10"
                fill="#6b7280"
              >
                {(maxValue * (1 - ratio)).toFixed(0)}
              </text>
            </g>
          ))}

          {/* Confidence band */}
          <path
            d={`M ${forecastData.forecast.map((d, i) => 
              `${(i / (forecastData.forecast.length - 1)) * 100},${((maxValue - d.confidence_upper) / maxValue) * 100}`
            ).join(' L ')} L ${forecastData.forecast.slice().reverse().map((d, i) => 
              `${((forecastData.forecast.length - 1 - i) / (forecastData.forecast.length - 1)) * 100},${((maxValue - d.confidence_lower) / maxValue) * 100}`
            ).join(' L ')} Z`}
            fill="rgba(59, 130, 246, 0.1)"
            stroke="none"
          />

          {/* Forecast line */}
          <path
            d={`M ${forecastData.forecast.map((d, i) => 
              `${(i / (forecastData.forecast.length - 1)) * 100},${((maxValue - d.predicted) / maxValue) * 100}`
            ).join(' L ')}`}
            fill="none"
            stroke="#3b82f6"
            strokeWidth="2"
          />

          {/* Data points */}
          {forecastData.forecast.map((d, i) => (
            <circle
              key={i}
              cx={`${(i / (forecastData.forecast.length - 1)) * 100}%`}
              cy={`${((maxValue - d.predicted) / maxValue) * 100}%`}
              r="3"
              fill="#3b82f6"
              className="hover:r-4 cursor-pointer"
            >
              <title>
                {formatTimestamp(d.timestamp)}: {d.predicted.toFixed(2)} kW
                (±{((d.confidence_upper - d.confidence_lower) / 2).toFixed(2)})
              </title>
            </circle>
          ))}
        </svg>

        {/* Time axis labels */}
        <div className="flex justify-between mt-2 text-xs text-gray-500">
          <span>{formatTimestamp(forecastData.forecast[0]?.timestamp || '')}</span>
          <span>
            {formatTimestamp(forecastData.forecast[Math.floor(forecastData.forecast.length / 2)]?.timestamp || '')}
          </span>
          <span>
            {formatTimestamp(forecastData.forecast[forecastData.forecast.length - 1]?.timestamp || '')}
          </span>
        </div>
      </div>

      {/* Legend */}
      <div className="flex justify-center mt-4 space-x-6 text-sm">
        <div className="flex items-center">
          <div className="w-4 h-0.5 bg-blue-500 mr-2"></div>
          <span>Predicted Load</span>
        </div>
        <div className="flex items-center">
          <div className="w-4 h-2 bg-blue-100 border border-blue-200 mr-2"></div>
          <span>Confidence Band</span>
        </div>
      </div>
    </div>
  );
}