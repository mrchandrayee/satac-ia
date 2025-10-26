"use client";

import React from 'react';
import { RULPrediction } from '../../types';

interface RULPredictionCardProps {
  prediction: RULPrediction;
}

export default function RULPredictionCard({ prediction }: RULPredictionCardProps) {
  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.8) return 'text-green-600 bg-green-100';
    if (confidence >= 0.6) return 'text-yellow-600 bg-yellow-100';
    if (confidence >= 0.4) return 'text-orange-600 bg-orange-100';
    return 'text-red-600 bg-red-100';
  };

  const getConfidenceIcon = (confidence: number) => {
    if (confidence >= 0.8) return '🟢';
    if (confidence >= 0.6) return '🟡';
    if (confidence >= 0.4) return '🟠';
    return '🔴';
  };

  const getUrgencyColor = (days: number) => {
    if (days > 365) return 'text-green-600';
    if (days > 180) return 'text-blue-600';
    if (days > 90) return 'text-yellow-600';
    if (days > 30) return 'text-orange-600';
    return 'text-red-600';
  };

  return (
    <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Remaining Useful Life</h3>
        <div className={`px-3 py-1 rounded-full text-sm font-medium ${getConfidenceColor(prediction.confidence)}`}>
          {getConfidenceIcon(prediction.confidence)} {(prediction.confidence * 100).toFixed(1)}% Confidence
        </div>
      </div>

      <div className="space-y-4">
        <div className="text-center">
          <div className={`text-4xl font-bold ${getUrgencyColor(prediction.remaining_life_days)}`}>
            {prediction.remaining_life_days}
          </div>
          <div className="text-sm text-gray-600">days remaining</div>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <span className="text-sm text-gray-600">Failure Mode:</span>
            <div className="font-medium text-gray-900 mt-1">{prediction.failure_mode}</div>
          </div>
          <div>
            <span className="text-sm text-gray-600">Prediction Date:</span>
            <div className="font-medium text-gray-900 mt-1">
              {new Date(prediction.prediction_date).toLocaleDateString()}
            </div>
          </div>
        </div>

        {prediction.contributing_factors.length > 0 && (
          <div>
            <h4 className="text-sm font-medium text-gray-900 mb-2">Contributing Factors</h4>
            <div className="space-y-1">
              {prediction.contributing_factors.map((factor, index) => (
                <div key={index} className="text-sm text-gray-600 bg-gray-50 p-2 rounded">
                  • {factor}
                </div>
              ))}
            </div>
          </div>
        )}

        {prediction.uncertainty_range && prediction.uncertainty_range.length === 2 && (
          <div>
            <h4 className="text-sm font-medium text-gray-900 mb-2">Uncertainty Range</h4>
            <div className="text-sm text-gray-600">
              {prediction.uncertainty_range[0]} - {prediction.uncertainty_range[1]} days
            </div>
          </div>
        )}

        <div className="pt-4 border-t border-gray-200">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">Equipment:</span>
            <span className="font-medium text-gray-900">{prediction.equipment_id}</span>
          </div>
        </div>
      </div>
    </div>
  );
}