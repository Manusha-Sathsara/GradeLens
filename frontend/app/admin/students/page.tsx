"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Student {
    id: number;
    index_number: string;
    initials: string | null;
    full_name: string | null;
    batch_year: number;
    cgpa: number;
    total_credits: number;
}

interface SGPAItem {
    semester: number;
    sgpa: number;
    credits: number;
}

interface ResultDetail {
    module_code: string;
    module_name: string;
    credits: number;
    grade: string;
    semester: number;
    grade_point: number;
}

interface StudentWithResults {
    index_number: string;
    initials: string | null;
    full_name: string | null;
    batch_year: number;
    cgpa: number;
    total_credits: number;
    results: ResultDetail[];
    sgpa_by_semester: SGPAItem[];
}

export default function StudentsPage() {
    const router = useRouter();
    const [students, setStudents] = useState<Student[]>([]);
    const [selectedStudent, setSelectedStudent] = useState<StudentWithResults | null>(null);
    const [loading, setLoading] = useState(true);
    const [listSortBy, setListSortBy] = useState<"index" | "name" | "gpa">("index");
    const [listSortOrder, setListSortOrder] = useState<"asc" | "desc">("asc");
    const [resultsSortBy, setResultsSortBy] = useState<"module" | "grade" | "semester">("module");
    const [resultsSortOrder, setResultsSortOrder] = useState<"asc" | "desc">("asc");

    // Edit modal state
    const [editingStudent, setEditingStudent] = useState<Student | null>(null);
    const [editIndexNumber, setEditIndexNumber] = useState("");
    const [editInitials, setEditInitials] = useState("");
    const [editFullName, setEditFullName] = useState("");
    const [editBatchYear, setEditBatchYear] = useState("");

    useEffect(() => {
        fetchStudents();
    }, [listSortBy, listSortOrder]);

    const fetchStudents = async () => {
        setLoading(true);
        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(
                `${API_URL}/api/students/?sort_by=${listSortBy}&order=${listSortOrder}`,
                { headers: { Authorization: `Bearer ${token}` } }
            );
            if (!response.ok) throw new Error("Failed to fetch students");
            const data = await response.json();
            setStudents(data);
        } catch (error) {
            console.error("Error fetching students:", error);
        } finally {
            setLoading(false);
        }
    };

    const fetchStudentResults = async (indexNumber: string) => {
        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(
                `${API_URL}/api/students/${indexNumber}/results?sort_by=${resultsSortBy}&order=${resultsSortOrder}`,
                { headers: { Authorization: `Bearer ${token}` } }
            );
            if (!response.ok) throw new Error("Failed to fetch student results");
            const data = await response.json();
            setSelectedStudent(data);
        } catch (error) {
            console.error("Error fetching student results:", error);
        }
    };

    useEffect(() => {
        if (selectedStudent) {
            fetchStudentResults(selectedStudent.index_number);
        }
    }, [resultsSortBy, resultsSortOrder]);

    const handleStudentClick = (student: Student) => {
        fetchStudentResults(student.index_number);
    };

    const handleEditClick = (student: Student, e: React.MouseEvent) => {
        e.stopPropagation();
        setEditingStudent(student);
        setEditIndexNumber(student.index_number);
        setEditInitials(student.initials || "");
        setEditFullName(student.full_name || "");
        setEditBatchYear(student.batch_year.toString());
    };

    const handleSaveEdit = async () => {
        if (!editingStudent) return;

        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(`${API_URL}/api/enrollment/students/${editingStudent.id}`, {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({
                    index_number: editIndexNumber,
                    initials: editInitials,
                    full_name: editFullName,
                    batch_year: parseInt(editBatchYear),
                    is_enrolled: true,
                }),
            });

            if (!response.ok) throw new Error("Failed to update student");

            setEditingStudent(null);
            fetchStudents();
            if (selectedStudent?.index_number === editingStudent.index_number) {
                fetchStudentResults(editIndexNumber);
            }
        } catch (error: any) {
            alert(error.message);
        }
    };

    const handleDeleteClick = async (student: Student, e: React.MouseEvent) => {
        e.stopPropagation();

        if (!confirm(`Are you sure you want to remove student ${student.index_number}?`)) {
            return;
        }

        try {
            const token = localStorage.getItem("access_token");
            const response = await fetch(`${API_URL}/api/enrollment/students/${student.id}`, {
                method: "DELETE",
                headers: { Authorization: `Bearer ${token}` },
            });

            if (!response.ok) throw new Error("Failed to delete student");

            if (selectedStudent?.index_number === student.index_number) {
                setSelectedStudent(null);
            }
            fetchStudents();
        } catch (error: any) {
            alert(error.message);
        }
    };

    const getCGPAColor = (cgpa: number) => {
        if (cgpa >= 3.7) return "text-green-700 bg-green-100";
        if (cgpa >= 3.0) return "text-blue-700 bg-blue-100";
        if (cgpa >= 2.0) return "text-yellow-700 bg-yellow-100";
        return "text-red-700 bg-red-100";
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
                            <Link href="/admin/modules" className="text-gray-700 hover:text-indigo-600">
                                Modules
                            </Link>
                            <Link href="/leaderboard" className="text-gray-700 hover:text-indigo-600">
                                Leaderboard
                            </Link>
                        </div>
                    </div>
                </div>
            </nav>

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                <h1 className="text-3xl font-bold text-gray-900 mb-8">Student Management</h1>

                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* Students List */}
                    <div className="lg:col-span-1">
                        <div className="bg-white rounded-xl shadow-sm p-6">
                            <h2 className="text-xl font-semibold mb-4 text-gray-900">Enrolled Students</h2>

                            {/* Sorting Controls */}
                            <div className="mb-4 space-y-2">
                                <select
                                    value={listSortBy}
                                    onChange={(e) => setListSortBy(e.target.value as any)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                                >
                                    <option value="index">Sort by Index</option>
                                    <option value="name">Sort by Name</option>
                                    <option value="gpa">Sort by GPA</option>
                                </select>
                                <button
                                    onClick={() => setListSortOrder(listSortOrder === "asc" ? "desc" : "asc")}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
                                >
                                    {listSortOrder === "asc" ? "↑ Ascending" : "↓ Descending"}
                                </button>
                            </div>

                            {loading ? (
                                <p className="text-gray-500">Loading...</p>
                            ) : (
                                <div className="space-y-2 max-h-[600px] overflow-y-auto">
                                    {students.map((student) => (
                                        <div
                                            key={student.id}
                                            className={`relative group p-4 rounded-lg border transition-all ${selectedStudent?.index_number === student.index_number
                                                ? "border-indigo-600 bg-indigo-50"
                                                : "border-gray-200 hover:border-indigo-300"
                                                }`}
                                        >
                                            <button
                                                onClick={() => handleStudentClick(student)}
                                                className="w-full text-left"
                                            >
                                                <div className="font-semibold text-gray-900">{student.index_number}</div>
                                                <div className="text-sm text-gray-600 truncate">
                                                    {student.full_name || student.initials || "N/A"}
                                                </div>
                                                <div className="text-xs text-gray-500 mt-1">Batch {student.batch_year}</div>
                                                <div className="mt-2">
                                                    <span
                                                        className={`px-2 py-1 text-xs font-semibold rounded ${getCGPAColor(
                                                            student.cgpa
                                                        )}`}
                                                    >
                                                        CGPA: {student.cgpa.toFixed(2)}
                                                    </span>
                                                </div>
                                            </button>

                                            {/* Edit/Delete buttons */}
                                            <div className="absolute top-2 right-2 flex space-x-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                                <button
                                                    onClick={(e) => handleEditClick(student, e)}
                                                    className="p-1 bg-blue-500 text-white rounded hover:bg-blue-600"
                                                    title="Edit student"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path
                                                            strokeLinecap="round"
                                                            strokeLinejoin="round"
                                                            strokeWidth={2}
                                                            d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
                                                        />
                                                    </svg>
                                                </button>
                                                <button
                                                    onClick={(e) => handleDeleteClick(student, e)}
                                                    className="p-1 bg-red-500 text-white rounded hover:bg-red-600"
                                                    title="Remove student"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path
                                                            strokeLinecap="round"
                                                            strokeLinejoin="round"
                                                            strokeWidth={2}
                                                            d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                                                        />
                                                    </svg>
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Student Details */}
                    <div className="lg:col-span-2">
                        {selectedStudent ? (
                            <div className="space-y-6">
                                {/* Student Profile */}
                                <div className="bg-white rounded-xl shadow-sm p-6">
                                    <div className="flex justify-between items-start mb-4">
                                        <div>
                                            <h2 className="text-2xl font-bold text-gray-900">
                                                {selectedStudent.full_name || selectedStudent.initials}
                                            </h2>
                                            <p className="text-gray-600">{selectedStudent.index_number}</p>
                                            <p className="text-sm text-gray-500">Batch {selectedStudent.batch_year}</p>
                                        </div>
                                        <div className="text-right">
                                            <div
                                                className={`inline-block px-4 py-2 rounded-lg font-bold text-2xl ${getCGPAColor(
                                                    selectedStudent.cgpa
                                                )}`}
                                            >
                                                {selectedStudent.cgpa.toFixed(2)}
                                            </div>
                                            <p className="text-xs text-gray-500 mt-1">CGPA</p>
                                            <p className="text-sm text-gray-600 mt-2">
                                                {selectedStudent.total_credits.toFixed(1)} credits
                                            </p>
                                        </div>
                                    </div>

                                    {/* SGPA by Semester */}
                                    <div className="mt-6">
                                        <h3 className="text-sm font-semibold text-gray-700 mb-3">SGPA by Semester</h3>
                                        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                                            {selectedStudent.sgpa_by_semester.map((sgpa) => (
                                                <div key={sgpa.semester} className="bg-gray-50 rounded-lg p-3 text-center">
                                                    <div className="text-xs text-gray-500">Semester {sgpa.semester}</div>
                                                    <div className="text-lg font-bold text-indigo-600">
                                                        {sgpa.sgpa.toFixed(2)}
                                                    </div>
                                                    <div className="text-xs text-gray-500">{sgpa.credits} credits</div>
                                                </div>
                                            ))}
                                        </div>
                                    </div>
                                </div>

                                {/* Individual Results */}
                                <div className="bg-white rounded-xl shadow-sm p-6">
                                    <h3 className="text-lg font-semibold text-gray-900 mb-4">Individual Results</h3>

                                    {/* Sorting Controls */}
                                    <div className="flex items-center space-x-4 mb-4">
                                        <span className="text-sm font-medium text-gray-700">Sort by:</span>
                                        <select
                                            value={resultsSortBy}
                                            onChange={(e) => setResultsSortBy(e.target.value as any)}
                                            className="px-3 py-1 border border-gray-300 rounded-lg text-sm"
                                        >
                                            <option value="module">Module Code</option>
                                            <option value="grade">Grade</option>
                                            <option value="semester">Semester</option>
                                        </select>
                                        <button
                                            onClick={() =>
                                                setResultsSortOrder(resultsSortOrder === "asc" ? "desc" : "asc")
                                            }
                                            className="px-3 py-1 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
                                        >
                                            {resultsSortOrder === "asc" ? "↑ Ascending" : "↓ Descending"}
                                        </button>
                                    </div>

                                    {/* Results Table */}
                                    <div className="overflow-x-auto">
                                        <table className="w-full">
                                            <thead className="bg-gray-50 border-b">
                                                <tr>
                                                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                        Module
                                                    </th>
                                                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                                                        Credits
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
                                                {selectedStudent.results.map((result, idx) => (
                                                    <tr key={idx} className="hover:bg-gray-50">
                                                        <td className="px-4 py-3">
                                                            <div className="font-medium text-gray-900">
                                                                {result.module_code}
                                                            </div>
                                                            <div className="text-xs text-gray-500">{result.module_name}</div>
                                                        </td>
                                                        <td className="px-4 py-3 text-sm text-gray-700">
                                                            {result.credits}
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
                                        d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
                                    />
                                </svg>
                                <h3 className="mt-2 text-sm font-medium text-gray-900">No student selected</h3>
                                <p className="mt-1 text-sm text-gray-500">
                                    Select a student from the list to view their profile and results
                                </p>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Edit Modal */}
            {editingStudent && (
                <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
                    <div className="bg-white rounded-xl p-6 max-w-md w-full mx-4">
                        <h3 className="text-xl font-bold text-gray-900 mb-4">Edit Student</h3>
                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Index Number</label>
                                <input
                                    type="text"
                                    value={editIndexNumber}
                                    onChange={(e) => setEditIndexNumber(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Initials</label>
                                <input
                                    type="text"
                                    value={editInitials}
                                    onChange={(e) => setEditInitials(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Full Name</label>
                                <input
                                    type="text"
                                    value={editFullName}
                                    onChange={(e) => setEditFullName(e.target.value)}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Batch Year</label>
                                <input
                                    type="number"
                                    value={editBatchYear}
                                    onChange={(e) => setEditBatchYear(e.target.value)}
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
                                onClick={() => setEditingStudent(null)}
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
