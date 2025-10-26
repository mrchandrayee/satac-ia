"use client";

import { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';
import type { CustomerMeterAssignment, MeterAssignmentRequest } from '@/types';

interface CustomerMeterAssignmentProps {
  customerId: string;
  onSuccess?: () => void;
}

export default function CustomerMeterAssignmentComponent({
  customerId,
  onSuccess
}: CustomerMeterAssignmentProps) {
  const [assignments, setAssignments] = useState<CustomerMeterAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [assigning, setAssigning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAssignForm, setShowAssignForm] = useState(false);
  const [assignmentForm, setAssignmentForm] = useState<MeterAssignmentRequest>({
    meter_id: '',
    installation_date: new Date().toISOString().split('T')[0],
    is_primary: false,
    installation_location: '',
    installer_name: '',
    installation_notes: '',
  });

  useEffect(() => {
    fetchAssignments();
  }, [customerId]);

  const fetchAssignments = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getCustomerMeters(customerId);

      if (response.error) {
        setError(response.error);
      } else {
        setAssignments((response.data as CustomerMeterAssignment[]) || []);
      }
    } catch (err) {
      setError('Failed to load meter assignments');
    } finally {
      setLoading(false);
    }
  };

  const handleAssignMeter = async () => {
    if (!assignmentForm.meter_id.trim()) {
      setError('Meter ID is required');
      return;
    }

    setAssigning(true);
    setError(null);

    try {
      const response = await apiClient.assignMeterToCustomer(customerId, assignmentForm);

      if (response.error) {
        setError(response.error);
      } else {
        setShowAssignForm(false);
        setAssignmentForm({
          meter_id: '',
          installation_date: new Date().toISOString().split('T')[0],
          is_primary: false,
          installation_location: '',
          installer_name: '',
          installation_notes: '',
        });
        fetchAssignments();
        onSuccess?.();
      }
    } catch (err) {
      setError('Failed to assign meter');
    } finally {
      setAssigning(false);
    }
  };

  const handleRemoveMeter = async (meterId: string) => {
    if (!confirm('Are you sure you want to remove this meter assignment?')) {
      return;
    }

    try {
      const response = await apiClient.removeMeterFromCustomer(customerId, meterId);

      if (response.error) {
        setError(response.error);
      } else {
        fetchAssignments();
        onSuccess?.();
      }
    } catch (err) {
      setError('Failed to remove meter assignment');
    }
  };

  const updateForm = (field: keyof MeterAssignmentRequest, value: string | boolean) => {
    setAssignmentForm(prev => ({ ...prev, [field]: value }));
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-lg shadow-sm border">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">Meter Assignments</h3>
            <p className="text-gray-600">Manage meters assigned to this customer</p>
          </div>
          <button
            onClick={() => setShowAssignForm(!showAssignForm)}
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            {showAssignForm ? 'Cancel' : 'Assign Meter'}
          </button>
        </div>

        {error && (
          <div className="mb-4 bg-red-50 border border-red-200 rounded-md p-4">
            <div className="text-red-800">{error}</div>
          </div>
        )}

        {/* Assignment Form */}
        {showAssignForm && (
          <div className="mb-6 p-4 bg-gray-50 rounded-lg">
            <h4 className="text-md font-semibold text-gray-900 mb-4">Assign New Meter</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Meter ID *
                </label>
                <input
                  type="text"
                  required
                  value={assignmentForm.meter_id}
                  onChange={(e) => updateForm('meter_id', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="Enter meter ID"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Installation Date *
                </label>
                <input
                  type="date"
                  required
                  value={assignmentForm.installation_date}
                  onChange={(e) => updateForm('installation_date', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Installation Location
                </label>
                <input
                  type="text"
                  value={assignmentForm.installation_location}
                  onChange={(e) => updateForm('installation_location', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="e.g., Main entrance, Basement"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Installer Name
                </label>
                <input
                  type="text"
                  value={assignmentForm.installer_name}
                  onChange={(e) => updateForm('installer_name', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="Technician name"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Installation Notes
                </label>
                <textarea
                  value={assignmentForm.installation_notes}
                  onChange={(e) => updateForm('installation_notes', e.target.value)}
                  rows={3}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  placeholder="Additional installation details"
                />
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="is_primary"
                  checked={assignmentForm.is_primary}
                  onChange={(e) => updateForm('is_primary', e.target.checked)}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="is_primary" className="ml-2 text-sm text-gray-700">
                  Set as primary meter
                </label>
              </div>
            </div>
            <div className="flex justify-end space-x-3 mt-4">
              <button
                onClick={() => setShowAssignForm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                onClick={handleAssignMeter}
                disabled={assigning}
                className="px-4 py-2 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {assigning ? 'Assigning...' : 'Assign Meter'}
              </button>
            </div>
          </div>
        )}

        {/* Assignments List */}
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Meter ID
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Installation Date
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Primary
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Location
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {assignments.map((assignment) => (
                <tr key={assignment.id} className="hover:bg-gray-50">
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                    {assignment.meter_id}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {new Date(assignment.installation_date).toLocaleDateString()}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {assignment.is_primary ? (
                      <span className="inline-flex px-2 py-1 text-xs font-semibold rounded-full bg-green-100 text-green-800">
                        Primary
                      </span>
                    ) : (
                      <span className="text-gray-400">-</span>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                      assignment.is_active
                        ? 'bg-green-100 text-green-800'
                        : 'bg-red-100 text-red-800'
                    }`}>
                      {assignment.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {assignment.installation_location || '-'}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium space-x-2">
                    <button
                      onClick={() => handleRemoveMeter(assignment.meter_id)}
                      className="text-red-600 hover:text-red-900"
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {assignments.length === 0 && (
          <div className="text-center py-8 text-gray-500">
            No meters assigned to this customer
          </div>
        )}
      </div>
    </div>
  );
}