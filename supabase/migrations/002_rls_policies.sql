-- GradeLens v2.0 — Hardened Row-Level Security (RLS) Policies & Leaderboard View
-- Zero SECURITY DEFINER exposure in public schema; initPlan-cached (select auth.uid()).

CREATE SCHEMA IF NOT EXISTS private;

-- Helper functions live in private schema (not exposed via PostgREST)
CREATE OR REPLACE FUNCTION private.current_app_role()
RETURNS TEXT
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, auth
AS $$
    SELECT COALESCE(
        (SELECT role FROM public.profiles WHERE auth_user_id = (select auth.uid()) LIMIT 1),
        ((select auth.jwt()) -> 'app_metadata' ->> 'role'),
        'student'
    );
$$;

CREATE OR REPLACE FUNCTION private.is_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, auth
AS $$
    SELECT private.current_app_role() IN ('admin', 'super_admin');
$$;

REVOKE ALL ON FUNCTION private.current_app_role() FROM PUBLIC;
REVOKE ALL ON FUNCTION private.is_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION private.current_app_role() TO authenticated;
GRANT EXECUTE ON FUNCTION private.is_admin() TO authenticated;

-- Auto-create profile and bind student record on Supabase Auth signup
CREATE OR REPLACE FUNCTION private.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    v_email TEXT := lower(trim(COALESCE(NEW.email, '')));
    v_prefix TEXT := upper(split_part(v_email, '@', 1));
    v_domain TEXT := split_part(v_email, '@', 2);
BEGIN
    IF v_email <> '' THEN
        INSERT INTO public.profiles (auth_user_id, email, full_name, role, is_active)
        VALUES (
            NEW.id,
            v_email,
            NULLIF(NEW.raw_user_meta_data ->> 'full_name', ''),
            COALESCE(NEW.raw_app_meta_data ->> 'role', 'student'),
            TRUE
        )
        ON CONFLICT (email) DO UPDATE
            SET auth_user_id = EXCLUDED.auth_user_id,
                updated_at = NOW();

        UPDATE public.students
        SET auth_user_id = NEW.id,
            profile_id = (SELECT id FROM public.profiles WHERE auth_user_id = NEW.id LIMIT 1),
            updated_at = NOW()
        WHERE auth_user_id IS NULL
          AND (
              lower(COALESCE(university_email, '')) = v_email
              OR (v_domain IN ('ms.sab.ac.lk', 'std.foc.sab.ac.lk', 'appsc.sab.ac.lk') AND upper(index_number) = v_prefix)
          );
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION private.handle_new_auth_user();

-- Enable RLS across all tables in public schema
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.degree_programs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.modules ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.students ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ocr_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ocr_staged_rows ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.result_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.identity_claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Profiles
CREATE POLICY profiles_select_own_or_admin ON public.profiles
    FOR SELECT TO authenticated
    USING ((select auth.uid()) = auth_user_id OR private.is_admin());

CREATE POLICY profiles_update_own_or_admin ON public.profiles
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = auth_user_id OR private.is_admin())
    WITH CHECK ((select auth.uid()) = auth_user_id OR private.is_admin());

CREATE POLICY profiles_insert_own_or_admin ON public.profiles
    FOR INSERT TO authenticated
    WITH CHECK ((select auth.uid()) = auth_user_id OR private.is_admin());

-- Academic Catalog (read-only for authenticated users, admin write)
CREATE POLICY departments_read_auth ON public.departments
    FOR SELECT TO authenticated USING (TRUE);
CREATE POLICY departments_admin_write ON public.departments
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

CREATE POLICY degree_programs_read_auth ON public.degree_programs
    FOR SELECT TO authenticated USING (TRUE);
CREATE POLICY degree_programs_admin_write ON public.degree_programs
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

CREATE POLICY modules_read_auth ON public.modules
    FOR SELECT TO authenticated USING (TRUE);
CREATE POLICY modules_admin_write ON public.modules
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

-- Students (Zero IDOR: students see ONLY their own row; admins see all)
CREATE POLICY students_select_own_or_admin ON public.students
    FOR SELECT TO authenticated
    USING ((select auth.uid()) = auth_user_id OR private.is_admin());

CREATE POLICY students_update_privacy_own ON public.students
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = auth_user_id OR private.is_admin())
    WITH CHECK ((select auth.uid()) = auth_user_id OR private.is_admin());

CREATE POLICY students_admin_insert ON public.students
    FOR INSERT TO authenticated
    WITH CHECK (private.is_admin());

CREATE POLICY students_admin_delete ON public.students
    FOR DELETE TO authenticated
    USING (private.is_admin());

-- Results & Result Attempts (Zero IDOR)
CREATE POLICY results_select_own_or_admin ON public.results
    FOR SELECT TO authenticated
    USING (
        private.is_admin()
        OR EXISTS (
            SELECT 1 FROM public.students s
            WHERE s.id = results.student_id AND s.auth_user_id = (select auth.uid())
        )
    );
CREATE POLICY results_admin_write ON public.results
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

CREATE POLICY attempts_select_own_or_admin ON public.result_attempts
    FOR SELECT TO authenticated
    USING (
        private.is_admin()
        OR EXISTS (
            SELECT 1 FROM public.students s
            WHERE s.id = result_attempts.student_id AND s.auth_user_id = (select auth.uid())
        )
    );
CREATE POLICY attempts_admin_write ON public.result_attempts
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

-- Identity Claims
CREATE POLICY claims_select_own_or_admin ON public.identity_claims
    FOR SELECT TO authenticated
    USING ((select auth.uid()) = auth_user_id OR private.is_admin());
CREATE POLICY claims_insert_own ON public.identity_claims
    FOR INSERT TO authenticated
    WITH CHECK ((select auth.uid()) = auth_user_id);
CREATE POLICY claims_admin_update ON public.identity_claims
    FOR UPDATE TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

-- OCR Staging (strictly Admin-only)
CREATE POLICY ocr_batches_admin_only ON public.ocr_batches
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());
CREATE POLICY ocr_staged_rows_admin_only ON public.ocr_staged_rows
    FOR ALL TO authenticated
    USING (private.is_admin()) WITH CHECK (private.is_admin());

-- Audit Logs (Admin read + insert only)
CREATE POLICY audit_logs_admin_select ON public.audit_logs
    FOR SELECT TO authenticated USING (private.is_admin());
CREATE POLICY audit_logs_admin_insert ON public.audit_logs
    FOR INSERT TO authenticated WITH CHECK (private.is_admin());

-- Cohort Leaderboard View (SECURITY INVOKER: honors RLS; shows full_name/initials when opted in without alias, NEVER email)
CREATE OR REPLACE VIEW public.leaderboard_public
WITH (security_invoker = true) AS
WITH gpa_rows AS (
    SELECT
        s.id AS student_id,
        CASE
            WHEN s.leaderboard_alias IS NOT NULL AND length(trim(s.leaderboard_alias)) > 0
                THEN s.leaderboard_alias
            WHEN s.leaderboard_opt_in
                THEN s.index_number
            ELSE 'ANON-' || lpad(s.id::text, 4, '0')
        END AS display_id,
        CASE
            WHEN s.leaderboard_opt_in = TRUE
                 AND (s.leaderboard_alias IS NULL OR length(trim(s.leaderboard_alias)) = 0)
                THEN s.full_name
            ELSE NULL
        END AS full_name,
        CASE
            WHEN s.leaderboard_opt_in = TRUE
                 AND (s.leaderboard_alias IS NULL OR length(trim(s.leaderboard_alias)) = 0)
                THEN s.initials
            ELSE NULL
        END AS initials,
        s.degree_program_code,
        s.batch_year,
        m.credits,
        CASE
            WHEN r.status IN ('HOLD', 'MEDICAL', 'WITHHELD')
                OR r.grade IN ('HOLD', 'MEDICAL', 'WITHHELD')
                THEN NULL
            WHEN r.attempt_number >= 2 AND COALESCE(r.grade_point, 0) > 2.00
                THEN 2.00
            ELSE CASE r.grade
                WHEN 'A+' THEN 4.00
                WHEN 'A'  THEN 4.00
                WHEN 'A-' THEN 3.70
                WHEN 'B+' THEN 3.30
                WHEN 'B'  THEN 3.00
                WHEN 'B-' THEN 2.70
                WHEN 'C+' THEN 2.30
                WHEN 'C'  THEN 2.00
                WHEN 'C-' THEN 1.70
                WHEN 'D+' THEN 1.30
                WHEN 'D'  THEN 1.00
                WHEN 'E'  THEN 0.00
                WHEN 'AB' THEN 0.00
                ELSE NULL
            END
        END AS effective_gp
    FROM public.students s
    JOIN public.results r ON r.student_id = s.id
    JOIN public.modules m ON m.id = r.module_id
    WHERE s.is_enrolled = TRUE
      AND m.is_gpa = TRUE
      AND m.category <> 'non_gpa'
),
aggregated AS (
    SELECT
        student_id,
        display_id,
        full_name,
        initials,
        degree_program_code,
        batch_year,
        COALESCE(SUM(credits) FILTER (WHERE effective_gp IS NOT NULL), 0) AS total_gpa_credits,
        CASE
            WHEN COALESCE(SUM(credits) FILTER (WHERE effective_gp IS NOT NULL), 0) > 0
            THEN TRUNC(
                (SUM(effective_gp * credits) FILTER (WHERE effective_gp IS NOT NULL)
                 / SUM(credits) FILTER (WHERE effective_gp IS NOT NULL))::numeric,
                2
            )::double precision
            ELSE 0.0
        END AS cgpa
    FROM gpa_rows
    GROUP BY student_id, display_id, full_name, initials, degree_program_code, batch_year
)
SELECT
    ROW_NUMBER() OVER (ORDER BY cgpa DESC, total_gpa_credits DESC, display_id ASC)::integer AS rank,
    display_id,
    full_name,
    initials,
    degree_program_code,
    batch_year,
    cgpa,
    total_gpa_credits
FROM aggregated
WHERE total_gpa_credits > 0;

REVOKE ALL ON public.leaderboard_public FROM anon;
GRANT SELECT ON public.leaderboard_public TO authenticated;

-- Private Storage bucket for uploaded result PDFs (admin-only access)
INSERT INTO storage.buckets (id, name, public)
VALUES ('result-sheets', 'result-sheets', FALSE)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY storage_result_sheets_admin_select ON storage.objects
    FOR SELECT TO authenticated
    USING (bucket_id = 'result-sheets' AND private.is_admin());

CREATE POLICY storage_result_sheets_admin_insert ON storage.objects
    FOR INSERT TO authenticated
    WITH CHECK (bucket_id = 'result-sheets' AND private.is_admin());

CREATE POLICY storage_result_sheets_admin_update ON storage.objects
    FOR UPDATE TO authenticated
    USING (bucket_id = 'result-sheets' AND private.is_admin())
    WITH CHECK (bucket_id = 'result-sheets' AND private.is_admin());

CREATE POLICY storage_result_sheets_admin_delete ON storage.objects
    FOR DELETE TO authenticated
    USING (bucket_id = 'result-sheets' AND private.is_admin());
