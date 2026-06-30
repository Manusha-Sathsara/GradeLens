/**
 * API Client for GradeLens Backend
 */

const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000';

class APIClient {
    private token: string | null = null;

    constructor() {
        // Load token from localStorage on client side
        if (typeof window !== 'undefined') {
            this.token = localStorage.getItem('access_token');
        }
    }

    setToken(token: string) {
        this.token = token;
        if (typeof window !== 'undefined') {
            localStorage.setItem('access_token', token);
        }
    }

    clearToken() {
        this.token = null;
        if (typeof window !== 'undefined') {
            localStorage.removeItem('access_token');
        }
    }

    private async request(endpoint: string, options: RequestInit = {}) {
        const headers: HeadersInit = {
            'Content-Type': 'application/json',
            ...options.headers,
        };

        if (this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }

        const response = await fetch(`${API_URL}${endpoint}`, {
            ...options,
            headers,
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Request failed' }));
            throw new Error(error.detail || 'Request failed');
        }

        return response.json();
    }

    // Authentication
    async login(username: string, password: string) {
        const data = await this.request('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ username, password }),
        });
        this.setToken(data.access_token);
        return data;
    }

    async logout() {
        this.clearToken();
    }

    // Modules
    async getModules() {
        return this.request('/api/modules/');
    }

    async createModule(code: string, name: string, credits: number) {
        return this.request('/api/modules/', {
            method: 'POST',
            body: JSON.stringify({ code, name, credits }),
        });
    }

    async updateModule(id: number, code: string, name: string, credits: number) {
        return this.request(`/api/modules/${id}`, {
            method: 'PUT',
            body: JSON.stringify({ code, name, credits }),
        });
    }

    async deleteModule(id: number) {
        return this.request(`/api/modules/${id}`, {
            method: 'DELETE',
        });
    }

    // Enrollment
    async uploadEnrollment(file: File) {
        const formData = new FormData();
        formData.append('file', file);

        const headers: HeadersInit = {};
        if (this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }

        const response = await fetch(`${API_URL}/api/enrollment/upload`, {
            method: 'POST',
            headers,
            body: formData,
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
            throw new Error(error.detail || 'Upload failed');
        }

        return response.json();
    }

    async getStudents(batchYear?: number) {
        const params = batchYear ? `?batch_year=${batchYear}` : '';
        return this.request(`/api/enrollment/students${params}`);
    }

    async updateStudent(id: number, data: { index_number: string; initials?: string; full_name?: string; batch_year: number; is_enrolled: boolean }) {
        return this.request(`/api/enrollment/students/${id}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    }

    async deleteStudent(id: number) {
        return this.request(`/api/enrollment/students/${id}`, {
            method: 'DELETE',
        });
    }

    // Results Upload
    async uploadResults(file: File) {
        const formData = new FormData();
        formData.append('file', file);

        const headers: HeadersInit = {};
        if (this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }

        const response = await fetch(`${API_URL}/api/upload/results`, {
            method: 'POST',
            headers,
            body: formData,
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
            throw new Error(error.detail || 'Upload failed');
        }

        return response.json();
    }

    // GPA & Leaderboard
    async getLeaderboard(batchYear?: number, limit: number = 100) {
        const params = new URLSearchParams();
        if (batchYear) params.append('batch_year', batchYear.toString());
        params.append('limit', limit.toString());

        return this.request(`/api/gpa/?${params}`);
    }

    async getStudentGPA(indexNumber: string) {
        return this.request(`/api/gpa/${indexNumber}`);
    }
}

export const api = new APIClient();
