"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Module {
    id: number;
    code: string;
    name: string;
    credits: number;
}

interface StudentResult {
    index_number: string;
    initials: string | null;
    full_name: string | null;
    grade: string;
    semester: number;
}

interface ModuleWithResults {
    id: number;
    code: string;
    name: string;
    credits: number;
    total_students: number;
    results: StudentResult[];
}

export default function ModulesPage() {
    const router = useRouter();
    const [modules, setModules] = useState<Module[]>([]);
    const [selectedModule, setSelectedModule] = useState<ModuleWithResults | null>(null);
    const [loading, setLoading] = useState(true);
    const [sortBy, setSortBy] = useState<"index" | "name" | "grade">("index");
    const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");

    // Edit modal state
    const [editingModule, setEditingModule] = useState<Module | null>(null);
    const [editCode, setEditCode] = useState("");
    const [editName, setEditName] = useState("");
    const [editCredits, setEditCredits] = useState("");

    useEffect(() => {
        fetchModules();
    }, []);

    const fetchModules = async () => {
        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(`${API_URL}/api/modules/`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!response.ok) throw new Error("Failed to fetch modules");
            const data = await response.json();
            setModules(data);
        } catch (error) {
            console.error("Error fetching modules:", error);
        } finally {
            setLoading(false);
        }
    };

    const fetchModuleResults = async (moduleId: number) => {
        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(
                `${API_URL}/api/modules/${moduleId}/results?sort_by=${sortBy}&order=${sortOrder}`,
                { headers: { Authorization: `Bearer ${token}` } }
            );
            if (!response.ok) throw new Error("Failed to fetch module results");
            const data = await response.json();
            setSelectedModule(data);
        } catch (error) {
            console.error("Error fetching module results:", error);
        }
    };

    useEffect(() => {
        if (selectedModule) {
            fetchModuleResults(selectedModule.id);
        }
    }, [sortBy, sortOrder]);

    const handleModuleClick = (module: Module) => {
        fetchModuleResults(module.id);
    };

    const handleEditClick = (module: Module, e: React.MouseEvent) => {
        e.stopPropagation();
        setEditingModule(module);
        setEditCode(module.code);
        setEditName(module.name);
        setEditCredits(module.credits.toString());
    };

    const handleSaveEdit = async () => {
        if (!editingModule) return;

        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(`${API_URL}/api/modules/${editingModule.id}`, {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({
                    code: editCode,
                    name: editName,
                    credits: parseFloat(editCredits),
                }),
            });

            if (!response.ok) throw new Error("Failed to update module");

            setEditingModule(null);
            fetchModules();
            if (selectedModule?.id === editingModule.id) {
                fetchModuleResults(editingModule.id);
            }
        } catch (error: any) {
            alert(error.message);
        }
    };

    const handleDeleteClick = async (module: Module, e: React.MouseEvent) => {
        e.stopPropagation();

        if (!confirm(`Are you sure you want to delete module ${module.code}?`)) {
            return;
        }

        try {
            const token = localStorage.getItem("access_token");

            // Try normal delete first
            let response = await fetch(`${API_URL}/api/modules/${module.id}`, {
                method: "DELETE",
                headers: { Authorization: `Bearer ${token}` },
            });

            // If it fails with 400, it might have results
            if (response.status === 400) {
                const error = await response.json();

                // Ask if user wants to force delete
                const forceDelete = confirm(
                    `${error.detail}\n\nDo you want to delete this module along with all student results? This cannot be undone.`
                );

                if (forceDelete) {
                    // Try again with force=true
                    response = await fetch(`${API_URL}/api/modules/${module.id}?force=true`, {
                        method: "DELETE",
                        headers: { Authorization: `Bearer ${token}` },
                    });

                    if (!response.ok) {
                        throw new Error("Failed to delete module");
                    }
                } else {
                    return; // User cancelled force delete
                }
            } else if (!response.ok) {
                throw new Error("Failed to delete module");
            }

            if (selectedModule?.id === module.id) {
                setSelectedModule(null);
            }
            fetchModules();
            alert("Module deleted successfully");
        } catch (error: any) {
            alert(error.message || "Failed to delete module");
        }
    };

    const getGradeColor = (grade: string) => {
        if (["A+", "A", "A-"].includes(grade)) return "text-green-700 bg-green-100";
        if (["B+", "B", "B-"].includes(grade)) return "text-blue-700 bg-blue-100";
        if (["C+", "C", "C-"].includes(grade)) return "text-yellow-700 bg-yellow-100";
        if (["D+", "D"].includes(grade)) return "text-orange-700 bg-orange-100";
        return "text-red-700 bg-red-100";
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
                                GradeLens
                            </span>
                        </div>
                        <div className="flex items-center space-x-4">
                            <Link href="/admin/dashboard" className="text-gray-700 hover:text-indigo-600">
                                Dashboard
                            </Link>
                            <Link href="/admin/students" className="text-gray-700 hover:text-indigo-600">
                                Students
                            </Link>
                            <Link href="/leaderboard" className="text-gray-700 hover:text-indigo-600">
                                Leaderboard
                            </Link>
                        </div>
                    </div>
                </div>
            </nav>

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                <h1 className="text-3xl font-bold text-gray-900 mb-8">Module Management</h1>

                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* Modules List */}
                    <div className="lg:col-span-1">
                        <div className="bg-white rounded-xl shadow-sm p-6">
                            <h2 className="text-xl font-semibold mb-4 text-gray-900">All Modules</h2>
                            {loading ? (
                                <p className="text-gray-500">Loading...</p>
                            ) : (
                                <div className="space-y-2">
                                    {modules.map((module) => (
                                        <div
                                            key={module.id}
                                            className={`relative group p-4 rounded-lg border transition-all ${selectedModule?.id === module.id
                                                ? "border-indigo-600 bg-indigo-50"
                                                : "border-gray-200 hover:border-indigo-300"
                                                }`}
                                        >
                                            <button
                                                onClick={() => handleModuleClick(module)}
                                                className="w-full text-left"
                                            >
                                                <div className="font-semibold text-gray-900">{module.code}</div>
                                                <div className="text-sm text-gray-600">{module.name}</div>
                                                <div className="text-xs text-gray-500 mt-1">{module.credits} credits</div>
                                            </button>

                                            {/* Edit/Delete buttons */}
                                            <div className="absolute top-2 right-2 flex space-x-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                                <button
                                                    onClick={(e) => handleEditClick(module, e)}
                                                    className="p-1 bg-blue-500 text-white rounded hover:bg-blue-600"
                                                    title="Edit module"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                                    </svg>
                                                </button>
                                                <button
                                                    onClick={(e) => handleDeleteClick(module, e)}
                                                    className="p-1 bg-red-500 text-white rounded hover:bg-red-600"
                                                    title="Delete module"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                                    </svg>
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Module Results */}
                    <div className="lg:col-span-2">
                        {selectedModule ? (
                            <div className="bg-white rounded-xl shadow-sm p-6">
                                <div className="flex justify-between items-start mb-6">
                                    <div>
                                        <h2 className="text-2xl font-bold text-gray-900">{selectedModule.code}</h2>
                                        <p className="text-gray-600">{selectedModule.name}</p>
                                        <p className="text-sm text-gray-500 mt-1">
                                            {selectedModule.credits} credits • {selectedModule.total_students} students
                                        </p>
                                    </div>
                                </div>

                                {/* Sorting Controls */}
                                <div className="flex items-center space-x-4 mb-4">
                                    <span className="text-sm font-medium text-gray-700">Sort by:</span>
                                    <select
                                        value={sortBy}
                                        onChange={(e) => setSortBy(e.target.value as any)}
                                        className="px-3 py-1 border border-gray-300 rounded-lg text-sm"
                                    >
                                        <option value="index">Index Number</option>
                                        <option value="name">Name (A-Z)</option>
                                        <option value="grade">Grade</option>
                                    </select>
                                    <button
                                        onClick={() => setSortOrder(sortOrder === "asc" ? "desc" : "asc")}
                                        className="px-3 py-1 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
                                    >
                                        {sortOrder === "asc" ? "↑ Ascending" : "↓ Descending"}
                                    </button>
                                </div>

                                {/* Results Table */}
                                <div className="overflow-x-auto">
                                    <table className="w-full">
                                        <thead className="bg-gray-50 border-b">
                                            <tr>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                    Index
                                                </th>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                    Name
                                                </th>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                    Grade
                                                </th>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                    Semester
                                                </th>
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-gray-200">
                                            {selectedModule.results.map((result, idx) => (
                                                <tr key={idx} className="hover:bg-gray-50">
                                                    <td className="px-4 py-3 text-sm font-medium text-gray-900">
                                                        {result.index_number}
                                                    </td>
                                                    <td className="px-4 py-3 text-sm text-gray-700">
                                                        {result.full_name || result.initials || "-"}
                                                    </td>
                                                    <td className="px-4 py-3">
                                                        <span
                                                            className={`px-2 py-1 text-xs font-semibold rounded ${getGradeColor(
                                                                result.grade
                                                            )}`}
                                                        >
                                                            {result.grade}
                                                        </span>
                                                    </td>
                                                    <td className="px-4 py-3 text-sm text-gray-700">
                                                        Semester {result.semester}
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        ) : (
                            <div className="bg-white rounded-xl shadow-sm p-12 text-center">
                                <svg
                                    className="mx-auto h-12 w-12 text-gray-400"
                                    fill="none"
                                    stroke="currentColor"
                                    viewBox="0 0 24 24"
                                >
                                    <path
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                        strokeWidth={2}
                                        d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                                    />
                                </svg>
                                <h3 className="mt-2 text-sm font-medium text-gray-900">No module selected</h3>
                                <p className="mt-1 text-sm text-gray-500">
                                    Select a module from the list to view student results
                                </p>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Edit Modal */}
            {editingModule && (
                <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
                    <div className="bg-white rounded-xl p-6 max-w-md w-full mx-4">
                        <h3 className="text-xl font-bold text-gray-900 mb-4">Edit Module</h3>
                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Module Code</label>
                                <input
                                    type="text"
                                    value={editCode}
                                    onChange={(e) => setEditCode(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Module Name</label>
                                <input
                                    type="text"
                                    value={editName}
                                    onChange={(e) => setEditName(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Credits</label>
                                <input
                                    type="number"
                                    step="0.5"
                                    value={editCredits}
                                    onChange={(e) => setEditCredits(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                        </div>
                        <div className="flex space-x-3 mt-6">
                            <button
                                onClick={handleSaveEdit}
                                className="flex-1 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
                            >
                                Save Changes
                            </button>
                            <button
                                onClick={() => setEditingModule(null)}
                                className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300"
                            >
                                Cancel
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
