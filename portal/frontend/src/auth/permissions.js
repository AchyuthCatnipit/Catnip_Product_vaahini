// Permissions come from the server (/api/auth/me). Super Admin can do everything.
export const can = (user, perm) =>
  !!user &&
  (!perm ||
    user.role === "super_admin" ||
    (user.permissions || []).includes(perm));

// Where each role starts after login
export const homeFor = (user) =>
  can(user, "dashboard.view")
    ? "/dashboard"
    : can(user, "requests.create")
      ? "/purchase/new-request"
      : "/profile";
