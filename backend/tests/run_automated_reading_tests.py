"""
Test runner for automated meter reading system reliability tests.
Executes comprehensive test suite and generates reliability report.
"""

import pytest
import sys
import os
import json
import time
from datetime import datetime
from typing import Dict, Any, List
import subprocess


class AutomatedReadingTestRunner:
    """Test runner for automated reading system reliability."""
    
    def __init__(self):
        self.test_results = {}
        self.start_time = None
        self.end_time = None
        
    def run_all_tests(self) -> Dict[str, Any]:
        """Run all automated reading system tests."""
        print("Starting Automated Meter Reading System Reliability Tests")
        print("=" * 60)
        
        self.start_time = datetime.utcnow()
        
        # Test suites to run
        test_suites = [
            {
                "name": "Reading Schedule Accuracy",
                "file": "test_automated_reading_system.py::TestReadingScheduleAccuracy",
                "description": "Tests reading schedule creation, batch processing, and execution accuracy"
            },
            {
                "name": "Communication Failure Recovery", 
                "file": "test_automated_reading_system.py::TestCommunicationFailureRecovery",
                "description": "Tests failure detection, retry mechanisms, and recovery strategies"
            },
            {
                "name": "Offline Synchronization",
                "file": "test_automated_reading_system.py::TestOfflineSynchronization", 
                "description": "Tests offline data storage and synchronization when connectivity restored"
            },
            {
                "name": "Billing System Integration",
                "file": "test_automated_reading_system.py::TestBillingSystemIntegration",
                "description": "Tests billing data export and integration reliability"
            },
            {
                "name": "System Reliability Integration",
                "file": "test_automated_reading_system.py::TestSystemReliabilityIntegration",
                "description": "Tests end-to-end system reliability and integration"
            },
            {
                "name": "Billing Data Accuracy",
                "file": "test_billing_integration_validation.py::TestBillingDataAccuracy",
                "description": "Tests billing data accuracy and validation"
            },
            {
                "name": "Export Format Validation",
                "file": "test_billing_integration_validation.py::TestExportFormatValidation", 
                "description": "Tests export format accuracy and compliance"
            },
            {
                "name": "Delivery Mechanism Validation",
                "file": "test_billing_integration_validation.py::TestDeliveryMechanismValidation",
                "description": "Tests delivery mechanism reliability"
            },
            {
                "name": "Billing System Compliance",
                "file": "test_billing_integration_validation.py::TestBillingSystemCompliance",
                "description": "Tests compliance with billing system requirements"
            }
        ]
        
        # Run each test suite
        for suite in test_suites:
            print(f"\nRunning: {suite['name']}")
            print(f"Description: {suite['description']}")
            print("-" * 40)
            
            result = self._run_test_suite(suite)
            self.test_results[suite['name']] = result
            
            # Print immediate results
            if result['passed']:
                print(f"✅ PASSED: {result['tests_passed']}/{result['total_tests']} tests")
            else:
                print(f"❌ FAILED: {result['tests_passed']}/{result['total_tests']} tests")
                if result['failures']:
                    print(f"Failures: {len(result['failures'])}")
        
        self.end_time = datetime.utcnow()
        
        # Generate comprehensive report
        report = self._generate_reliability_report()
        
        return report
    
    def _run_test_suite(self, suite: Dict[str, str]) -> Dict[str, Any]:
        """Run a single test suite."""
        try:
            # Run pytest for the specific test suite
            cmd = [
                sys.executable, "-m", "pytest",
                suite['file'],
                "-v",
                "--tb=short",
                "--json-report",
                "--json-report-file=test_results.json"
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=os.path.dirname(__file__)
            )
            
            # Parse results
            test_result = {
                "passed": result.returncode == 0,
                "total_tests": 0,
                "tests_passed": 0,
                "tests_failed": 0,
                "duration": 0.0,
                "failures": [],
                "output": result.stdout,
                "errors": result.stderr
            }
            
            # Try to parse JSON report if available
            json_report_path = os.path.join(os.path.dirname(__file__), "test_results.json")
            if os.path.exists(json_report_path):
                try:
                    with open(json_report_path, 'r') as f:
                        json_report = json.load(f)
                    
                    test_result.update({
                        "total_tests": json_report.get("summary", {}).get("total", 0),
                        "tests_passed": json_report.get("summary", {}).get("passed", 0),
                        "tests_failed": json_report.get("summary", {}).get("failed", 0),
                        "duration": json_report.get("duration", 0.0)
                    })
                    
                    # Extract failure details
                    for test in json_report.get("tests", []):
                        if test.get("outcome") == "failed":
                            test_result["failures"].append({
                                "test_name": test.get("nodeid", ""),
                                "error": test.get("call", {}).get("longrepr", "")
                            })
                    
                    os.remove(json_report_path)  # Cleanup
                    
                except Exception as e:
                    print(f"Warning: Could not parse JSON report: {e}")
            
            return test_result
            
        except Exception as e:
            return {
                "passed": False,
                "total_tests": 0,
                "tests_passed": 0,
                "tests_failed": 1,
                "duration": 0.0,
                "failures": [{"test_name": suite['name'], "error": str(e)}],
                "output": "",
                "errors": str(e)
            }
    
    def _generate_reliability_report(self) -> Dict[str, Any]:
        """Generate comprehensive reliability report."""
        total_tests = sum(result['total_tests'] for result in self.test_results.values())
        total_passed = sum(result['tests_passed'] for result in self.test_results.values())
        total_failed = sum(result['tests_failed'] for result in self.test_results.values())
        total_duration = sum(result['duration'] for result in self.test_results.values())
        
        overall_success_rate = (total_passed / total_tests * 100) if total_tests > 0 else 0
        
        # Categorize results by reliability aspect
        reliability_aspects = {
            "Schedule Accuracy": ["Reading Schedule Accuracy"],
            "Failure Recovery": ["Communication Failure Recovery", "Offline Synchronization"],
            "Data Quality": ["Billing Data Accuracy", "Export Format Validation"],
            "System Integration": ["Billing System Integration", "System Reliability Integration"],
            "Compliance": ["Delivery Mechanism Validation", "Billing System Compliance"]
        }
        
        aspect_results = {}
        for aspect, test_names in reliability_aspects.items():
            aspect_tests = sum(
                self.test_results.get(name, {}).get('total_tests', 0) 
                for name in test_names if name in self.test_results
            )
            aspect_passed = sum(
                self.test_results.get(name, {}).get('tests_passed', 0)
                for name in test_names if name in self.test_results
            )
            
            aspect_results[aspect] = {
                "total_tests": aspect_tests,
                "tests_passed": aspect_passed,
                "success_rate": (aspect_passed / aspect_tests * 100) if aspect_tests > 0 else 0
            }
        
        # Generate report
        report = {
            "test_execution": {
                "start_time": self.start_time.isoformat() if self.start_time else None,
                "end_time": self.end_time.isoformat() if self.end_time else None,
                "total_duration": (self.end_time - self.start_time).total_seconds() if self.start_time and self.end_time else 0,
                "test_duration": total_duration
            },
            "overall_results": {
                "total_test_suites": len(self.test_results),
                "total_tests": total_tests,
                "tests_passed": total_passed,
                "tests_failed": total_failed,
                "overall_success_rate": overall_success_rate,
                "reliability_grade": self._calculate_reliability_grade(overall_success_rate)
            },
            "reliability_aspects": aspect_results,
            "detailed_results": self.test_results,
            "recommendations": self._generate_recommendations()
        }
        
        return report
    
    def _calculate_reliability_grade(self, success_rate: float) -> str:
        """Calculate reliability grade based on success rate."""
        if success_rate >= 98:
            return "A+ (Excellent)"
        elif success_rate >= 95:
            return "A (Very Good)"
        elif success_rate >= 90:
            return "B+ (Good)"
        elif success_rate >= 85:
            return "B (Acceptable)"
        elif success_rate >= 80:
            return "C+ (Needs Improvement)"
        elif success_rate >= 70:
            return "C (Poor)"
        else:
            return "F (Critical Issues)"
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on test results."""
        recommendations = []
        
        # Analyze failure patterns
        total_tests = sum(result['total_tests'] for result in self.test_results.values())
        total_passed = sum(result['tests_passed'] for result in self.test_results.values())
        success_rate = (total_passed / total_tests * 100) if total_tests > 0 else 0
        
        if success_rate < 95:
            recommendations.append("Overall system reliability is below target (95%). Review failed tests and implement fixes.")
        
        # Check specific areas
        for test_name, result in self.test_results.items():
            if not result['passed']:
                if "Communication Failure" in test_name:
                    recommendations.append("Communication failure recovery needs improvement. Review retry mechanisms and alternative communication paths.")
                elif "Billing" in test_name:
                    recommendations.append("Billing system integration has issues. Verify data accuracy and export format compliance.")
                elif "Schedule" in test_name:
                    recommendations.append("Reading schedule accuracy needs attention. Review batch processing and timing mechanisms.")
                elif "Offline" in test_name:
                    recommendations.append("Offline synchronization reliability needs improvement. Review data storage and sync mechanisms.")
        
        # General recommendations
        if success_rate >= 95:
            recommendations.append("System reliability is excellent. Continue monitoring and maintain current quality standards.")
        elif success_rate >= 90:
            recommendations.append("System reliability is good. Focus on addressing remaining issues to achieve excellence.")
        else:
            recommendations.append("System reliability requires significant improvement. Prioritize fixing critical failures.")
        
        return recommendations
    
    def print_report(self, report: Dict[str, Any]):
        """Print formatted reliability report."""
        print("\n" + "=" * 80)
        print("AUTOMATED METER READING SYSTEM RELIABILITY REPORT")
        print("=" * 80)
        
        # Overall results
        overall = report['overall_results']
        print(f"\nOVERALL RESULTS:")
        print(f"  Total Test Suites: {overall['total_test_suites']}")
        print(f"  Total Tests: {overall['total_tests']}")
        print(f"  Tests Passed: {overall['tests_passed']}")
        print(f"  Tests Failed: {overall['tests_failed']}")
        print(f"  Success Rate: {overall['overall_success_rate']:.1f}%")
        print(f"  Reliability Grade: {overall['reliability_grade']}")
        
        # Reliability aspects
        print(f"\nRELIABILITY ASPECTS:")
        for aspect, result in report['reliability_aspects'].items():
            status = "✅" if result['success_rate'] >= 95 else "⚠️" if result['success_rate'] >= 80 else "❌"
            print(f"  {status} {aspect}: {result['success_rate']:.1f}% ({result['tests_passed']}/{result['total_tests']})")
        
        # Test suite details
        print(f"\nTEST SUITE DETAILS:")
        for suite_name, result in report['detailed_results'].items():
            status = "✅ PASSED" if result['passed'] else "❌ FAILED"
            print(f"  {status} {suite_name}: {result['tests_passed']}/{result['total_tests']} tests")
            
            if result['failures']:
                print(f"    Failures:")
                for failure in result['failures'][:3]:  # Show first 3 failures
                    print(f"      - {failure['test_name']}")
        
        # Recommendations
        print(f"\nRECOMMENDATIONS:")
        for i, recommendation in enumerate(report['recommendations'], 1):
            print(f"  {i}. {recommendation}")
        
        # Execution info
        execution = report['test_execution']
        print(f"\nEXECUTION INFO:")
        print(f"  Start Time: {execution['start_time']}")
        print(f"  End Time: {execution['end_time']}")
        print(f"  Total Duration: {execution['total_duration']:.1f} seconds")
        
        print("\n" + "=" * 80)
    
    def save_report(self, report: Dict[str, Any], filename: str = None):
        """Save report to JSON file."""
        if not filename:
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            filename = f"automated_reading_reliability_report_{timestamp}.json"
        
        filepath = os.path.join(os.path.dirname(__file__), filename)
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\nReport saved to: {filepath}")


def main():
    """Main function to run automated reading system tests."""
    runner = AutomatedReadingTestRunner()
    
    try:
        # Run all tests
        report = runner.run_all_tests()
        
        # Print report
        runner.print_report(report)
        
        # Save report
        runner.save_report(report)
        
        # Exit with appropriate code
        overall_success = report['overall_results']['overall_success_rate']
        if overall_success >= 95:
            print("\n🎉 System reliability is EXCELLENT!")
            sys.exit(0)
        elif overall_success >= 80:
            print("\n⚠️  System reliability needs IMPROVEMENT!")
            sys.exit(1)
        else:
            print("\n🚨 System reliability has CRITICAL ISSUES!")
            sys.exit(2)
            
    except Exception as e:
        print(f"\n❌ Test execution failed: {e}")
        sys.exit(3)


if __name__ == "__main__":
    main()