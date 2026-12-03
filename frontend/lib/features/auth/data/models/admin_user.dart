class TwoFactorChallenge {
  const TwoFactorChallenge({
    required this.challengeId,
    required this.email,
    required this.expiresInSeconds,
  });

  final String challengeId;
  final String email;
  final int expiresInSeconds;

  factory TwoFactorChallenge.fromJson(Map<String, dynamic> json) {
    return TwoFactorChallenge(
      challengeId: json['challenge_id']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      expiresInSeconds: (json['expires_in_seconds'] as num?)?.toInt() ?? 600,
    );
  }
}

class AdminUser {
  const AdminUser({
    required this.id,
    required this.email,
    required this.fullName,
    required this.role,
    required this.isActive,
    required this.createdAt,
    this.lastLoginAt,
  });

  final String id;
  final String email;
  final String fullName;
  final String role;
  final bool isActive;
  final DateTime? lastLoginAt;
  final DateTime createdAt;

  String get displayRole {
    switch (role) {
      case 'super_admin':
        return 'Super Administrator';
      case 'admin':
      default:
        return 'Administrator';
    }
  }

  String get initials {
    final parts = fullName.trim().split(RegExp(r'\s+'));
    if (parts.isEmpty || parts.first.isEmpty) {
      return email.isNotEmpty ? email[0].toUpperCase() : 'A';
    }
    if (parts.length == 1) {
      return parts.first[0].toUpperCase();
    }
    return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
  }

  factory AdminUser.fromJson(Map<String, dynamic> json) {
    return AdminUser(
      id: json['id']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      fullName: json['full_name']?.toString() ?? 'BakeBridge Admin',
      role: json['role']?.toString() ?? 'admin',
      isActive: json['is_active'] as bool? ?? true,
      lastLoginAt: json['last_login_at'] != null
          ? DateTime.tryParse(json['last_login_at'].toString())
          : null,
      createdAt: json['created_at'] != null
          ? (DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now())
          : DateTime.now(),
    );
  }
}

class DashboardModulePlaceholder {
  const DashboardModulePlaceholder({
    required this.key,
    required this.title,
    required this.description,
    required this.status,
  });

  final String key;
  final String title;
  final String description;
  final String status;

  factory DashboardModulePlaceholder.fromJson(Map<String, dynamic> json) {
    return DashboardModulePlaceholder(
      key: json['key']?.toString() ?? '',
      title: json['title']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      status: json['status']?.toString() ?? 'coming_soon',
    );
  }
}

class DashboardSummary {
  const DashboardSummary({
    required this.admin,
    required this.environment,
    required this.message,
    required this.modules,
  });

  final AdminUser admin;
  final String environment;
  final String message;
  final List<DashboardModulePlaceholder> modules;

  factory DashboardSummary.fromJson(Map<String, dynamic> json) {
    final rawModules = json['modules'] as List<dynamic>? ?? const [];
    return DashboardSummary(
      admin: AdminUser.fromJson(json['admin'] as Map<String, dynamic>),
      environment: json['environment']?.toString() ?? 'production',
      message: json['message']?.toString() ?? '',
      modules: rawModules
          .whereType<Map<String, dynamic>>()
          .map(DashboardModulePlaceholder.fromJson)
          .toList(),
    );
  }
}
