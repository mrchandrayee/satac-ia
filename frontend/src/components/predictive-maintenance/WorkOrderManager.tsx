"use client";

import React, { useState, useEffect } from 'react';
import { WorkOrder } from '../../types';
import { apiClient } from '../../lib/api';

interface WorkOrderManagerProps {
  equipmentId?: string;
}

export default function WorkOrderManager({ equipmentId }: WorkOrderManagerProps) {
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedWorkOrder, setSelectedWorkOrder] = useState<WorkOrder | null>(null);

  useEffect(() => {
    loadWorkOrders();
  }, [equipmentId]);

  const loadWorkOrders = async () => {
    try {
      setLoading(true);
      const response = await apiClient.getWorkOrders({
        equipment_id: equipmentId,
        limit: 50
      });
      if (response.error) {
        setError(response.error);
      } else {
        setWorkOrders((response.data as any)?.items || []);
      }
    } catch (err) {
      setError('Failed to load work orders');
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'draft': return 'text-gray-600 bg-gray-100';
      case 'scheduled': return 'text-blue-600 bg-blue-100';
      case 'in_progress': return 'text-yellow-600 bg-yellow-100';
      case 'completed': return 'text-green-600 bg-green-100';
      case 'cancelled': return 'text-red-600 bg-red-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'emergency': return 'text-red-600 bg-red-100';
      case 'high': return 'text-orange-600 bg-orange-100';
      case 'medium': return 'text-yellow-600 bg-yellow-100';
      case 'low': return 'text-green-600 bg-green-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString();
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-gray-900">Work Orders</h2>
        <button
          onClick={loadWorkOrders}
          className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
        >
          Refresh
        </button>
      </div>

      {workOrders.length === 0 ? (
        <div className="text-center py-8 text-gray-500">
          No work orders found
        </div>
      ) : (
        <div className="grid gap-4">
          {workOrders.map((workOrder) => (
            <div
              key={workOrder.work_order_id}
              className="bg-white rounded-lg shadow-md p-6 border border-gray-200 hover:shadow-lg transition-shadow cursor-pointer"
              onClick={() => setSelectedWorkOrder(workOrder)}
            >
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-gray-900">{workOrder.title}</h3>
                  <p className="text-sm text-gray-600">{workOrder.work_order_id}</p>
                </div>
                <div className="flex space-x-2">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getPriorityColor(workOrder.priority)}`}>
                    {workOrder.priority}
                  </span>
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(workOrder.status)}`}>
                    {workOrder.status}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                <div>
                  <span className="text-sm text-gray-600">Equipment:</span>
                  <div className="font-medium text-gray-900">{workOrder.equipment_name}</div>
                </div>
                <div>
                  <span className="text-sm text-gray-600">Type:</span>
                  <div className="font-medium text-gray-900">{workOrder.maintenance_type}</div>
                </div>
                <div>
                  <span className="text-sm text-gray-600">Progress:</span>
                  <div className="font-medium text-gray-900">{workOrder.completion_percentage}%</div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm text-gray-600">
                <div>
                  <span>Requested: {formatDate(workOrder.requested_date)}</span>
                </div>
                <div>
                  <span>Estimated Cost: ${workOrder.estimated_cost?.toLocaleString()}</span>
                </div>
              </div>

              {workOrder.description && (
                <div className="mt-3">
                  <p className="text-sm text-gray-700 line-clamp-2">{workOrder.description}</p>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {selectedWorkOrder && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full mx-4 max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-semibold text-gray-900">Work Order Details</h2>
                <button
                  onClick={() => setSelectedWorkOrder(null)}
                  className="text-gray-400 hover:text-gray-600"
                >
                  ✕
                </button>
              </div>

              <div className="space-y-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <h3 className="text-lg font-medium text-gray-900 mb-3">Basic Information</h3>
                    <div className="space-y-2">
                      <div><span className="font-medium">ID:</span> {selectedWorkOrder.work_order_id}</div>
                      <div><span className="font-medium">Title:</span> {selectedWorkOrder.title}</div>
                      <div><span className="font-medium">Equipment:</span> {selectedWorkOrder.equipment_name}</div>
                      <div><span className="font-medium">Type:</span> {selectedWorkOrder.maintenance_type}</div>
                      <div><span className="font-medium">Priority:</span> {selectedWorkOrder.priority}</div>
                      <div><span className="font-medium">Status:</span> {selectedWorkOrder.status}</div>
                    </div>
                  </div>

                  <div>
                    <h3 className="text-lg font-medium text-gray-900 mb-3">Schedule & Cost</h3>
                    <div className="space-y-2">
                      <div><span className="font-medium">Requested:</span> {formatDate(selectedWorkOrder.requested_date)}</div>
                      {selectedWorkOrder.scheduled_start_date && (
                        <div><span className="font-medium">Scheduled Start:</span> {formatDate(selectedWorkOrder.scheduled_start_date)}</div>
                      )}
                      {selectedWorkOrder.scheduled_end_date && (
                        <div><span className="font-medium">Scheduled End:</span> {formatDate(selectedWorkOrder.scheduled_end_date)}</div>
                      )}
                      <div><span className="font-medium">Estimated Hours:</span> {selectedWorkOrder.estimated_total_hours}</div>
                      <div><span className="font-medium">Estimated Cost:</span> ${selectedWorkOrder.estimated_cost?.toLocaleString()}</div>
                      <div><span className="font-medium">Progress:</span> {selectedWorkOrder.completion_percentage}%</div>
                    </div>
                  </div>
                </div>

                {selectedWorkOrder.description && (
                  <div>
                    <h3 className="text-lg font-medium text-gray-900 mb-3">Description</h3>
                    <p className="text-gray-700">{selectedWorkOrder.description}</p>
                  </div>
                )}

                {selectedWorkOrder.assigned_supervisor && (
                  <div>
                    <h3 className="text-lg font-medium text-gray-900 mb-3">Assignment</h3>
                    <div className="space-y-2">
                      <div><span className="font-medium">Supervisor:</span> {selectedWorkOrder.assigned_supervisor}</div>
                      {selectedWorkOrder.assigned_technicians.length > 0 && (
                        <div><span className="font-medium">Technicians:</span> {selectedWorkOrder.assigned_technicians.join(', ')}</div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}