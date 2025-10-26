"use client";

import React from 'react';
import { FailurePrediction } from '../../types';

interface FailurePredictionCardProps {
  prediction: FailurePrediction;
}

export default function FailurePredictionCard({ prediction }: FailurePredictionCardProps) {
  const getWarningLevelColor = (level: string) => {
    switch (level) {
      case 'low': return 'text-green-600 bg-green-100';
      case 'medium': return 'text-yellow-600 bg-yellow-100';
      case 'high': return 'text-orange-600 bg-orange-100';
      case 'critical': return 'text-red-600 bg-red-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getWarningLevelIcon = (level: string) => {
    switch (level) {
      case 'low': return '🟢';
      case 'medium': return '🟡';
      case 'high': return '🟠';
      case 'critical': return '🔴';
      default: return '⚪';
    }
  };

  const getProbabilityColor = (probability: number) => {
    if (probability < 0.1) return 'text-green-600';
    if (probability < 0.3) return 'text-yellow-600';
    if (probability < 0.5) return 'text-orange-600';
    return 'text-red-600';
  };

  return (
    <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Failure Prediction</h3>
        <div className={`px-3 py-1 rounded-full text-sm font-medium ${getWarningLevelColor(prediction.warning_level)}`}>
          {getWarningLevelIcon(prediction.warning_level)} {prediction.warning_level}
        </div>
      </div>

      <div className="space-y-4">
        <div className="text-center">
          <div className={`text-3xl font-bold ${getProbabilityColor(prediction.failure_probability)}`}>
            {(prediction.failure_probability * 100).toFixed(1)}%
          </div>
          <div className="text-sm text-gray-600">failure probability</div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <span className="text-sm text-gray-600">Predicted Failure Time:</span>
            <div className="font-medium text-gray-900 mt-1">
              {new Date(prediction.predicted_failure_time).toLocaleString()}
            </div>
          </div>
          <div>
            <span className="text-sm text-gray-600">Failure Mode:</span>
            <div className="font-medium text-gray-900 mt-1">{prediction.failure_mode}</div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <span className="text-sm text-gray-600">Confidence:</span>
            <div className="font-medium text-gray-900 mt-1">{(prediction.confidence * 100).toFixed(1)}%</div>
          </div>
          <div>
            <span className="text-sm text-gray-600">Prediction Date:</span>
            <div className="font-medium text-gray-900 mt-1">
              {new Date(prediction.prediction_date).toLocaleDateString()}
            </div>
          </div>
        </div>

        {prediction.key_indicators && prediction.key_indicators.length > 0 && (
          <div>
            <h4 className="text-sm font-medium text-gray-900 mb-2">Key Indicators</h4>
            <div className="space-y-2">
              {prediction.key_indicators.map((indicator, index) => (
                <div key={index} className="flex items-center justify-between text-sm bg-gray-50 p-2 rounded">
                  <span className="text-gray-700">{indicator.indicator}</span>
                  <div className="flex items-center space-x-2">
                    <span className="text-gray-600">Value: {indicator.value.toFixed(2)}</span>
                    <span className="text-gray-600">Threshold: {indicator.threshold.toFixed(2)}</span>
                    <span className={`font-medium ${
                      indicator.contribution > 0 ? 'text-red-600' : 'text-green-600'
                    }`}>
                      {indicator.contribution > 0 ? '+' : ''}{(indicator.contribution * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>
              ))}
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