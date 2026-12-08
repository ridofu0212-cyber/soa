export type Role = "CUSTOMER" | "ADMIN";
export type Page<T> = { items: T[]; total: number; limit: number; offset: number };
export type Profile = {
  user_id: string; email: string; full_name: string; phone: string | null;
  date_of_birth: string | null; address: string | null; updated_at: string;
};
export type ProductInput = {
  name: string; min_amount: number; max_amount: number; annual_interest_rate: string;
  allowed_terms_months: number[]; is_active: boolean;
};
export type Product = ProductInput & { id: string };
export type LoanInput = { requested_amount: number; term_months: number };
export type ScheduleRow = {
  installment_number: number; due_date: string; opening_principal: number;
  principal_due: number; interest_due: number; total_due: number;
};
export type Preview = LoanInput & {
  loan_start_date: string; annual_interest_rate: string; total_interest: number;
  total_payable: number; schedule: ScheduleRow[];
};
export type Application = LoanInput & {
  id: string; product_id: string; status: "PENDING" | "APPROVED" | "REJECTED";
  rejection_code: string | null; rejection_reason: string | null;
  submitted_at: string; user_id: string;
};
export type ApplicationDetail = Application & { loan_id: string | null; schedule: ScheduleRow[] | null };
export type Loan = {
  id: string; application_id: string; user_id: string; principal_amount: number;
  annual_interest_rate: string; term_months: number; loan_start_date: string;
  outstanding_principal: number; status: "ACTIVE" | "CLOSED";
};
export type Installment = ScheduleRow & {
  id: string; loan_id: string; principal_paid: number; interest_paid: number; paid_at: string | null;
  is_payable: boolean; status: "PAID" | "UNPAID" | "OVERDUE";
};
export type Transaction = {
  id: string; user_id: string; installment_id: string; loan_id: string; operation_id: string;
  amount: number; status: "PENDING" | "SUCCESS" | "FAILED" | "REQUIRES_RECONCILIATION";
  failure_code: string | null; created_at: string; updated_at: string; completed_at: string | null;
};
