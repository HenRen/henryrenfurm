/**
 * TypeScript types generated from the Supabase schema (WBS 0.1.2).
 * Keep in sync with supabase/migrations/001_initial_schema.sql.
 *
 * In production, generate these automatically with:
 *   npx supabase gen types typescript --project-id <ref> > lib/types/database.ts
 */

export type StripeStatus =
  | "trialing"
  | "active"
  | "past_due"
  | "canceled"
  | "incomplete"
  | "inactive";

export type UserRole = "owner" | "admin" | "member";

export interface Database {
  public: {
    Tables: {
      tenants: {
        Relationships: [];
        Row: {
          id: string;
          name: string;
          slug: string;
          stripe_customer_id: string | null;
          stripe_subscription_id: string | null;
          stripe_status: StripeStatus;
          trial_ends_at: string | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          name: string;
          slug: string;
          stripe_customer_id?: string | null;
          stripe_subscription_id?: string | null;
          stripe_status?: StripeStatus;
          trial_ends_at?: string | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          name?: string;
          slug?: string;
          stripe_customer_id?: string | null;
          stripe_subscription_id?: string | null;
          stripe_status?: StripeStatus;
          trial_ends_at?: string | null;
          created_at?: string;
          updated_at?: string;
        };
      };
      profiles: {
        Relationships: [];
        Row: {
          id: string;
          tenant_id: string;
          role: UserRole;
          full_name: string | null;
          avatar_url: string | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id: string;
          tenant_id: string;
          role?: UserRole;
          full_name?: string | null;
          avatar_url?: string | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          tenant_id?: string;
          role?: UserRole;
          full_name?: string | null;
          avatar_url?: string | null;
          created_at?: string;
          updated_at?: string;
        };
      };
    };
    Views: { [_ in never]: never };
    Functions: {
      my_tenant_id: {
        Args: Record<string, never>;
        Returns: string;
      };
      tenant_is_active: {
        Args: Record<string, never>;
        Returns: boolean;
      };
    };
    Enums: { [_ in never]: never };
    CompositeTypes: { [_ in never]: never };
  };
}

// Convenience row types — use these throughout the app
export type Tenant = Database["public"]["Tables"]["tenants"]["Row"];
export type TenantInsert = Database["public"]["Tables"]["tenants"]["Insert"];
export type TenantUpdate = Database["public"]["Tables"]["tenants"]["Update"];

export type Profile = Database["public"]["Tables"]["profiles"]["Row"];
export type ProfileInsert = Database["public"]["Tables"]["profiles"]["Insert"];
export type ProfileUpdate = Database["public"]["Tables"]["profiles"]["Update"];

// Full user context — profile joined with tenant
export interface UserContext {
  profile: Profile;
  tenant: Tenant;
}
