"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";

export default function AdminDashboard() {
    const router = useRouter();
    const [activeTab, setActiveTab] = useState<"enrollment" | "results" | "modules">("enrollment");

    // Enrollment state
    const [enrollmentFile, setEnrollmentFile] = useState<File | null>(null);
    const [enrollmentLoading, setEnrollmentLoading] = useState(false);
    const [enrollmentResult, setEnrollmentResult] = useState<any>(null);

    // Results state
    const [resultsFile, setResultsFile] = useState<File | null>(null);
    const [resultsLoading, setResultsLoading] = useState(false);
    const [resultsData, setResultsData] = useState<any>(null);

    // Module state
    const [moduleCode, setModuleCode] = useState("");
    const [moduleName, setModuleName] = useState("");
    const [moduleCredits, setModuleCredits] = useState("");
    const [moduleLoading, setModuleLoading] = useState(false);

    const handleEnrollmentUpload = async () => {
        if (!enrollmentFile) return;

        setEnrollmentLoading(true);
        try {
            const result = await api.uploadEnrollment(enrollmentFile);
            setEnrollmentResult(result);
            setEnrollmentFile(null);
        } catch (err: any) {
            alert(err.message);
        } finally {
            setEnrollmentLoading(false);
        }
    };

    const handleResultsUpload = async () => {
        if (!resultsFile) return;

        setResultsLoading(true);
        try {
            const result = await api.uploadResults(resultsFile);
            setResultsData(result);
            setResultsFile(null);
        } catch (err: any) {
            alert(err.message);
        } finally {
            setResultsLoading(false);
        }
    };

    const handleCreateModule = async (e: React.FormEvent) => {
        e.preventDefault();
        setModuleLoading(true);

        try {
            await api.createModule(moduleCode, moduleName, parseFloat(moduleCredits));
            alert("Module created successfully!");
            setModuleCode("");
            setModuleName("");
            setModuleCredits("");
        } catch (err: any) {
            alert(err.message);
        } finally {
            setModuleLoading(false);
        }
    };

    const handleLogout = () => {
        api.logout();
        router.push("/");
    };

    return (
        <div className="min-h-screen bg-gray-50">
            {/* Header */}
            <nav className="bg-white border-b">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div className="flex justify-between items-center h-16">
                        <div className="flex items-center space-x-2">
                            <div className="w-8 h-8 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-lg"></div>
                            <span className="text-2xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
                                GradeLens Admin
                            </span>
                        </div>
                        <div className="flex items-center space-x-4">
                            <Link href="/admin/modules" className="text-gray-700 hover:text-indigo-600">
                                Modules
                            </Link>
                            <Link href="/admin/students" className="text-gray-700 hover:text-indigo-600">
                                Students
                            </Link>
                            <Link href="/leaderboard" className="text-gray-700 hover:text-indigo-600">
                                Leaderboard
                            </Link>
                            <button
                                onClick={handleLogout}
                                className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300"
                            >
                                Logout
                            </button>
                        </div>
                    </div>
                </div>
            </nav>

            {/* Main Content */}
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                <h1 className="text-3xl font-bold text-gray-900 mb-8">Admin Dashboard</h1>

                {/* Tabs */}
                <div className="flex space-x-4 mb-8 border-b">
                    <button
                        onClick={() => setActiveTab("enrollment")}
                        className={`px-4 py-2 font-medium ${activeTab === "enrollment"
                            ? "text-indigo-600 border-b-2 border-indigo-600"
                            : "text-gray-600 hover:text-gray-900"
                            }`}
                    >
                        Upload Enrollment
                    </button>
                    <button
                        onClick={() => setActiveTab("results")}
                        className={`px-4 py-2 font-medium ${activeTab === "results"
                            ? "text-indigo-600 border-b-2 border-indigo-600"
                            : "text-gray-600 hover:text-gray-900"
                            }`}
                    >
                        Upload Results
                    </button>
                    <button
                        onClick={() => setActiveTab("modules")}
                        className={`px-4 py-2 font-medium ${activeTab === "modules"
                            ? "text-indigo-600 border-b-2 border-indigo-600"
                            : "text-gray-600 hover:text-gray-900"
                            }`}
                    >
                        Manage Modules
                    </button>
                </div>

                {/* Enrollment Tab */}
                {activeTab === "enrollment" && (
                    <div className="bg-white rounded-xl shadow-sm p-8">
                        <h2 className="text-2xl font-semibold mb-4">Upload Student Enrollment List</h2>
                        <p className="text-gray-600 mb-6">
                            Upload a CSV, Excel, or image file containing student enrollment data.
                        </p>

                        <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center">
                            <input
                                type="file"
                                accept=".csv,.xlsx,.xls,.png,.jpg,.jpeg"
                                onChange={(e) => setEnrollmentFile(e.target.files?.[0] || null)}
                                className="hidden"
                                id="enrollment-upload"
                            />
                            <label htmlFor="enrollment-upload" className="cursor-pointer">
                                <div className="text-gray-600">
                                    <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                                    </svg>
                                    <p className="mt-2">Click to upload or drag and drop</p>
                                    <p className="text-sm text-gray-500">CSV, Excel, or Image files</p>
                                </div>
                            </label>

                            {enrollmentFile && (
                                <div className="mt-4">
                                    <p className="text-sm font-medium text-gray-900">{enrollmentFile.name}</p>
                                    <button
                                        onClick={handleEnrollmentUpload}
                                        disabled={enrollmentLoading}
                                        className="mt-4 px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                                    >
                                        {enrollmentLoading ? "Uploading..." : "Upload"}
                                    </button>
                                </div>
                            )}
                        </div>

                        {enrollmentResult && (
                            <div className="mt-6 bg-green-50 border border-green-200 rounded-lg p-4">
                                <p className="text-green-800 font-medium">
                                    ✓ Successfully enrolled {enrollmentResult.enrolled_count} students
                                    {enrollmentResult.duplicates > 0 && ` (${enrollmentResult.duplicates} updated)`}
                                </p>
                            </div>
                        )}
                    </div>
                )}

                {/* Results Tab */}
                {activeTab === "results" && (
                    <div className="bg-white rounded-xl shadow-sm p-8">
                        <h2 className="text-2xl font-semibold mb-4">Upload Result Sheet</h2>
                        <p className="text-gray-600 mb-6">
                            Upload a scanned result sheet image. AI will extract grades automatically.
                        </p>

                        <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center">
                            <input
                                type="file"
                                accept=".png,.jpg,.jpeg"
                                onChange={(e) => setResultsFile(e.target.files?.[0] || null)}
                                className="hidden"
                                id="results-upload"
                            />
                            <label htmlFor="results-upload" className="cursor-pointer">
                                <div className="text-gray-600">
                                    <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                                    </svg>
                                    <p className="mt-2">Click to upload result sheet image</p>
                                    <p className="text-sm text-gray-500">PNG or JPG format</p>
                                </div>
                            </label>

                            {resultsFile && (
                                <div className="mt-4">
                                    <p className="text-sm font-medium text-gray-900">{resultsFile.name}</p>
                                    <button
                                        onClick={handleResultsUpload}
                                        disabled={resultsLoading}
                                        className="mt-4 px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                                    >
                                        {resultsLoading ? "Processing..." : "Upload & Process"}
                                    </button>
                                </div>
                            )}
                        </div>

                        {resultsData && (
                            <div className="mt-6 space-y-4">
                                <div className={`border rounded-lg p-4 ${resultsData.success ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'}`}>
                                    <p className={`font-medium ${resultsData.success ? 'text-green-800' : 'text-red-800'}`}>
                                        {resultsData.success ? '✓' : '✗'} Module: {resultsData.module}
                                    </p>
                                    <p className="text-sm mt-1">
                                        Saved: {resultsData.saved} | Skipped: {resultsData.skipped}
                                    </p>
                                </div>

                                {resultsData.warnings && resultsData.warnings.length > 0 && (
                                    <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                                        <p className="font-medium text-yellow-800 mb-2">Warnings:</p>
                                        <ul className="text-sm text-yellow-700 space-y-1">
                                            {resultsData.warnings.slice(0, 5).map((w: any, i: number) => (
                                                <li key={i}>
                                                    {w.index}: {w.reason}
                                                </li>
                                            ))}
                                        </ul>
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                )}

                {/* Modules Tab */}
                {activeTab === "modules" && (
                    <div className="bg-white rounded-xl shadow-sm p-8">
                        <h2 className="text-2xl font-semibold mb-4 text-gray-900">Create New Module</h2>

                        <form onSubmit={handleCreateModule} className="space-y-4 max-w-md">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">
                                    Module Code
                                </label>
                                <input
                                    type="text"
                                    value={moduleCode}
                                    onChange={(e) => setModuleCode(e.target.value)}
                                    required
                                    placeholder="e.g., IS2104"
                                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">
                                    Module Name
                                </label>
                                <input
                                    type="text"
                                    value={moduleName}
                                    onChange={(e) => setModuleName(e.target.value)}
                                    required
                                    placeholder="e.g., Database Systems"
                                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">
                                    Credits
                                </label>
                                <input
                                    type="number"
                                    step="0.5"
                                    value={moduleCredits}
                                    onChange={(e) => setModuleCredits(e.target.value)}
                                    required
                                    placeholder="e.g., 3.0"
                                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                                />
                            </div>

                            <button
                                type="submit"
                                disabled={moduleLoading}
                                className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                            >
                                {moduleLoading ? "Creating..." : "Create Module"}
                            </button>
                        </form>
                    </div>
                )}
            </div>
        </div>
    );
}
