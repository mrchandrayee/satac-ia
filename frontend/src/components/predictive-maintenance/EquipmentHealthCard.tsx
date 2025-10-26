"use client";

import React from 'react';
import { EquipmentHealth } from '../../types';

interface EquipmentHealthCardProps {
  equipment: EquipmentHealth;
  onViewDetails?: (equipmentId: string) => void;
}

export default function EquipmentHealthCard({ equipment, onViewDetails }: EquipmentHealthCardProps) {
  const getHealthColor = (status: string) => {
    switch (status) {
      case 'excellent': return 'text-green-600 bg-green-100';
      case 'good': return 'text-blue-600 bg-blue-100';
      case 'fair': return 'text-yellow-600 bg-yellow-100';
      case 'poor': return 'text-orange-600 bg-orange-100';
      case 'critical': return 'text-red-600 bg-red-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getHealthIcon = (status: string) => {
    switch (status) {
      case 'excellent': return '🟢';
      case 'good': return '🔵';
      case 'fair': return '🟡';
      case 'poor': return '🟠';
      case 'critical': return '🔴';
      default: return '⚪';
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">{equipment.equipment_id}</h3>
        <div className={`px-3 py-1 rounded-full text-sm font-medium ${getHealthColor(equipment.health_status)}`}>
          {getHealthIcon(equipment.health_status)} {equipment.health_status}
        </div>
      </div>

      <div className="space-y-3">
        <div>
          <div className="flex justify-between text-sm text-gray-600 mb-1">
            <span>Health Score</span>
            <span>{equipment.overall_health_score}/100</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className={`h-2 rounded-full ${
                equipment.overall_health_score >= 80 ? 'bg-green-500' :
                equipment.overall_health_score >= 60 ? 'bg-yellow-500' :
                equipment.overall_health_score >= 40 ? 'bg-orange-500' : 'bg-red-500'
              }`}
              style={{ width: `${equipment.overall_health_score}%` }}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="text-gray-600">Active Anomalies:</span>
            <span className="ml-2 font-medium text-red-600">{equipment.anomalies.length}</span>
          </div>
          <div>
            <span className="text-gray-600">Recommendations:</span>
            <span className="ml-2 font-medium text-blue-600">{equipment.recommendations.length}</span>
          </div>
        </div>

        {equipment.anomalies.length > 0 && (
          <div className="mt-3">
            <h4 className="text-sm font-medium text-gray-900 mb-2">Recent Anomalies</h4>
            <div className="space-y-1">
              {equipment.anomalies.slice(0, 2).map((anomaly, index) => (
                <div key={index} className="text-xs text-red-600 bg-red-50 p-2 rounded">
                  {anomaly.description}
                </div>
              ))}
            </div>
          </div>
        )}

        {equipment.recommendations.length > 0 && (
          <div className="mt-3">
            <h4 className="text-sm font-medium text-gray-900 mb-2">Recommendations</h4>
            <div className="space-y-1">
              {equipment.recommendations.slice(0, 2).map((rec, index) => (
                <div key={index} className="text-xs text-blue-600 bg-blue-50 p-2 rounded">
                  {rec}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="pt-3 border-t border-gray-200">
          <button
            onClick={() => onViewDetails?.(equipment.equipment_id)}
            className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 transition-colors text-sm font-medium"
          >
            View Details
          </button>
        </div>
      </div>
    </div>
  );
}