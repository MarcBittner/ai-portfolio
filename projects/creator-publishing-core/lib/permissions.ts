import { AppError } from "./errors";

export const ROLES = ["owner", "manager", "creator", "viewer"] as const;
export type Role = (typeof ROLES)[number];

export const PERMISSIONS = [
  "post:create",
  "post:edit",
  "post:schedule",
  "post:publish",
  "channel:connect",
  "billing:view",
  "billing:manage",
  "member:manage",
  "notifications:manage_own",
  "activity:view",
] as const;
export type Permission = (typeof PERMISSIONS)[number];

const ALL: Permission[] = [...PERMISSIONS];

export const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  owner: ALL,
  manager: [
    "post:create",
    "post:edit",
    "post:schedule",
    "post:publish",
    "channel:connect",
    "billing:view",
    "notifications:manage_own",
    "activity:view",
  ],
  creator: ["post:create", "post:edit", "post:schedule", "notifications:manage_own", "activity:view"],
  viewer: ["notifications:manage_own"],
};

export function isRole(value: string): value is Role {
  return (ROLES as readonly string[]).includes(value);
}

export function permissionsFor(role: string): Permission[] {
  return isRole(role) ? ROLE_PERMISSIONS[role] : [];
}

export function can(role: string, permission: Permission): boolean {
  return permissionsFor(role).includes(permission);
}

export function assertCan(role: string, permission: Permission): void {
  if (!can(role, permission)) {
    const allowed = permissionsFor(role).join(", ") || "none";
    throw new AppError(
      "FORBIDDEN",
      `Role "${role}" cannot ${permission}. Allowed for this role: ${allowed}.`,
    );
  }
}

/** Creators own their posts; managers and owners can edit any post in the workspace. */
export function canActOnPost(
  member: { id: string; role: string },
  post: { authorId: string },
  permission: Permission,
): boolean {
  if (!can(member.role, permission)) return false;
  if (member.role === "creator") return post.authorId === member.id;
  return true;
}

export function roleMatrix(): { role: Role; permissions: Permission[] }[] {
  return ROLES.map((role) => ({ role, permissions: ROLE_PERMISSIONS[role] }));
}
