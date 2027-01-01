-- Review and run as schema owner only after the approved migrations.
-- Supply the restricted role with psql -v runtime_role=YOUR_RUNTIME_ROLE.
GRANT SELECT, INSERT ON privacy_app_privacynotice, visitor_app_visitortype,
    visitor_app_registrationpolicy, visitor_app_visit, visitor_app_consentevidence,
    visitor_app_registrationupload, induction_app_inductioncontent,
    induction_app_inductionprogress, induction_app_inductionattempt TO :"runtime_role";
GRANT UPDATE (name, code, is_active, updated_at) ON visitor_app_visitortype TO :"runtime_role";
GRANT UPDATE (enabled) ON visitor_app_registrationpolicy, induction_app_inductioncontent TO :"runtime_role";
GRANT UPDATE (state) ON visitor_app_visit TO :"runtime_role";
GRANT UPDATE (seconds, attempts, passed) ON induction_app_inductionprogress TO :"runtime_role";
GRANT INSERT ON visitor_app_registrationevent TO :"runtime_role";
