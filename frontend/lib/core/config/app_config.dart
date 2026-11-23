class AppConfig {
  const AppConfig._();

  static const String supabaseUrl = String.fromEnvironment(
    'SUPABASE_URL',
    defaultValue: '',
  );

  static const String supabaseAnonKey = String.fromEnvironment(
    'SUPABASE_ANON_KEY',
    defaultValue: '',
  );

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  static const String appOrigin = String.fromEnvironment(
    'APP_ORIGIN',
    defaultValue: '',
  );

  static const String publicWebsiteUrl = 'https://www.bakebridge.shop/';

  static bool get isSupabaseConfigured =>
      supabaseUrl.trim().isNotEmpty && supabaseAnonKey.trim().isNotEmpty;

  static String get resetPasswordRedirectUrl {
    if (appOrigin.trim().isNotEmpty) {
      return '${appOrigin.trim().replaceAll(RegExp(r'/+$'), '')}/reset-password';
    }
    final base = Uri.base;
    if (base.hasScheme && base.host.isNotEmpty) {
      return '${base.origin}/reset-password';
    }
    return 'https://admin.bakebridge.shop/reset-password';
  }
}
