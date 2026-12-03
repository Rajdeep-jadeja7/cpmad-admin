import 'package:dio/dio.dart';
import 'package:supabase_flutter/supabase_flutter.dart' as sb;

import 'package:bakebridge_admin/core/config/app_config.dart';
import 'package:bakebridge_admin/core/network/api_client.dart';
import 'package:bakebridge_admin/features/auth/data/models/admin_user.dart';

class AuthExceptionMessage implements Exception {
  const AuthExceptionMessage(this.message, {this.code});

  final String message;
  final String? code;

  @override
  String toString() => message;
}

class TwoFactorPendingException implements Exception {
  const TwoFactorPendingException({
    required this.challengeId,
    required this.email,
  });

  final String challengeId;
  final String email;
}

abstract class AuthRepository {
  Stream<sb.AuthState> get authStateChanges;
  bool get hasCurrentSession;

  Future<TwoFactorChallenge> signInWithPassword({
    required String email,
    required String password,
  });

  Future<AdminUser> verifyTwoFactorCode({
    required String challengeId,
    required String email,
    required String code,
  });

  Future<void> resendTwoFactorCode({required String email});

  Future<AdminUser?> restoreAndVerifySession();

  Future<void> sendPasswordResetEmail({
    required String email,
    required String redirectTo,
  });

  Future<void> updatePassword({required String newPassword});

  Future<void> signOut();

  Future<DashboardSummary> fetchDashboardSummary();
}

class SupabaseAuthRepository implements AuthRepository {
  SupabaseAuthRepository({
    required sb.SupabaseClient? supabaseClient,
    required ApiClient apiClient,
  })  : _supabase = supabaseClient,
        _apiClient = apiClient;

  final sb.SupabaseClient? _supabase;
  final ApiClient _apiClient;

  sb.SupabaseClient get _client {
    final client = _supabase;
    if (client == null || !AppConfig.isSupabaseConfigured) {
      throw const AuthExceptionMessage(
        'Supabase authentication is not configured yet. Provide SUPABASE_URL and SUPABASE_ANON_KEY.',
        code: 'not_configured',
      );
    }
    return client;
  }

  @override
  Stream<sb.AuthState> get authStateChanges =>
      _supabase?.auth.onAuthStateChange ?? const Stream.empty();

  @override
  bool get hasCurrentSession => _supabase?.auth.currentSession != null;

  @override
  Future<TwoFactorChallenge> signInWithPassword({
    required String email,
    required String password,
  }) async {
    final client = _client;
    final normalizedEmail = email.trim().toLowerCase();
    try {
      final response = await client.auth.signInWithPassword(
        email: normalizedEmail,
        password: password,
      );
      if (response.session == null) {
        throw const AuthExceptionMessage(
          'Could not establish an active authentication session.',
        );
      }

      // 1. Validate administrator authorization on FastAPI & open 2FA challenge lock
      final challengeResponse = await _apiClient.dio.post<Map<String, dynamic>>(
        '/api/v1/auth/2fa/start',
      );
      final data = challengeResponse.data;
      if (data == null || data['challenge_id'] == null) {
        await _safeSignOut(client);
        throw const AuthExceptionMessage(
          'Unable to initialize two-factor verification on the server.',
        );
      }
      final challenge = TwoFactorChallenge.fromJson(data);

      // 2. Ask Supabase Auth to send the 6-digit email OTP
      await client.auth.signInWithOtp(
        email: challenge.email,
        shouldCreateUser: false,
      );

      return challenge;
    } on AuthExceptionMessage {
      rethrow;
    } on sb.AuthException catch (e) {
      await _safeSignOut(client);
      throw AuthExceptionMessage(_mapSupabaseAuthError(e));
    } on DioException catch (e) {
      await _safeSignOut(client);
      throw AuthExceptionMessage(_mapDioError(e));
    } catch (_) {
      await _safeSignOut(client);
      throw const AuthExceptionMessage(
        'An unexpected error occurred while signing in. Please try again.',
      );
    }
  }

  @override
  Future<AdminUser> verifyTwoFactorCode({
    required String challengeId,
    required String email,
    required String code,
  }) async {
    final client = _client;
    try {
      final otpResponse = await client.auth.verifyOTP(
        email: email.trim().toLowerCase(),
        token: code.trim(),
        type: sb.OtpType.email,
      );
      if (otpResponse.session == null) {
        throw const AuthExceptionMessage(
          'Invalid or expired verification code. Please try again.',
        );
      }

      final completeResponse = await _apiClient.dio.post<Map<String, dynamic>>(
        '/api/v1/auth/2fa/complete',
        data: {'challenge_id': challengeId},
      );
      final data = completeResponse.data;
      if (data == null || data['admin'] is! Map<String, dynamic>) {
        throw const AuthExceptionMessage(
          'Invalid verification response from server.',
        );
      }
      return AdminUser.fromJson(data['admin'] as Map<String, dynamic>);
    } on AuthExceptionMessage {
      rethrow;
    } on sb.AuthException catch (e) {
      throw AuthExceptionMessage(_mapSupabaseOtpError(e));
    } on DioException catch (e) {
      throw AuthExceptionMessage(_mapDioError(e));
    } catch (_) {
      throw const AuthExceptionMessage(
        'Could not verify the 6-digit code. Please try again.',
      );
    }
  }

  @override
  Future<void> resendTwoFactorCode({required String email}) async {
    final client = _client;
    try {
      await client.auth.signInWithOtp(
        email: email.trim().toLowerCase(),
        shouldCreateUser: false,
      );
    } on sb.AuthException catch (e) {
      throw AuthExceptionMessage(_mapSupabaseAuthError(e));
    } catch (_) {
      throw const AuthExceptionMessage(
        'Unable to resend verification code right now. Please try again.',
      );
    }
  }

  @override
  Future<AdminUser?> restoreAndVerifySession() async {
    final client = _supabase;
    if (client == null || client.auth.currentSession == null) {
      return null;
    }
    try {
      final apiResponse = await _apiClient.dio.get<Map<String, dynamic>>(
        '/api/v1/auth/me',
      );
      final data = apiResponse.data;
      if (data == null) {
        await _safeSignOut(client);
        return null;
      }
      return AdminUser.fromJson(data);
    } on DioException catch (e) {
      final status = e.response?.statusCode;
      final data = e.response?.data;
      if (status == 403 && data is Map<String, dynamic>) {
        final detail = data['detail'];
        if (detail is Map<String, dynamic> &&
            detail['code'] == 'two_factor_required' &&
            detail['challenge_id'] != null &&
            detail['email'] != null) {
          throw TwoFactorPendingException(
            challengeId: detail['challenge_id'].toString(),
            email: detail['email'].toString(),
          );
        }
      }
      if (status == 401 || status == 403) {
        await _safeSignOut(client);
        throw AuthExceptionMessage(_mapDioError(e));
      }
      await _safeSignOut(client);
      return null;
    } catch (_) {
      await _safeSignOut(client);
      return null;
    }
  }

  @override
  Future<void> sendPasswordResetEmail({
    required String email,
    required String redirectTo,
  }) async {
    final client = _client;
    try {
      await client.auth.resetPasswordForEmail(
        email.trim().toLowerCase(),
        redirectTo: redirectTo,
      );
    } on sb.AuthException catch (e) {
      throw AuthExceptionMessage(_mapSupabaseAuthError(e));
    } catch (_) {
      throw const AuthExceptionMessage(
        'Unable to send password reset email right now. Please try again.',
      );
    }
  }

  @override
  Future<void> updatePassword({required String newPassword}) async {
    final client = _client;
    if (client.auth.currentSession == null) {
      throw const AuthExceptionMessage(
        'Your password reset link has expired or is invalid. Please request a new link.',
        code: 'recovery_session_missing',
      );
    }
    try {
      await client.auth.updateUser(
        sb.UserAttributes(password: newPassword),
      );
      await _safeSignOut(client);
    } on sb.AuthException catch (e) {
      throw AuthExceptionMessage(_mapSupabaseAuthError(e));
    } catch (_) {
      throw const AuthExceptionMessage(
        'Unable to update password. Please request a new reset link and try again.',
      );
    }
  }

  @override
  Future<void> signOut() async {
    final client = _supabase;
    if (client == null) return;
    if (client.auth.currentSession != null) {
      try {
        await _apiClient.dio.post<void>('/api/v1/auth/logout');
      } catch (_) {
        // Proceed with Supabase local/remote sign-out even if backend audit fails.
      }
    }
    await _safeSignOut(client);
  }

  @override
  Future<DashboardSummary> fetchDashboardSummary() async {
    try {
      final response = await _apiClient.dio.get<Map<String, dynamic>>(
        '/api/v1/dashboard/summary',
      );
      final data = response.data;
      if (data == null) {
        throw const AuthExceptionMessage('Empty dashboard response from server.');
      }
      return DashboardSummary.fromJson(data);
    } on DioException catch (e) {
      throw AuthExceptionMessage(_mapDioError(e));
    }
  }

  Future<void> _safeSignOut(sb.SupabaseClient client) async {
    try {
      await client.auth.signOut();
    } catch (_) {}
  }

  String _mapSupabaseAuthError(sb.AuthException e) {
    final lower = e.message.toLowerCase();
    if (lower.contains('invalid login credentials')) {
      return 'Invalid email address or password. Please check your credentials and try again.';
    }
    if (lower.contains('email not confirmed')) {
      return 'This administrator email address has not been confirmed yet.';
    }
    if (lower.contains('too many requests') ||
        lower.contains('rate limit') ||
        lower.contains('security purposes')) {
      return 'Too many verification email requests. Please wait a minute and try again.';
    }
    return e.message;
  }

  String _mapSupabaseOtpError(sb.AuthException e) {
    final lower = e.message.toLowerCase();
    if (lower.contains('expired') || lower.contains('invalid') || lower.contains('token')) {
      return 'The 6-digit verification code is invalid or has expired. Please check or resend the code.';
    }
    if (lower.contains('rate limit') || lower.contains('too many')) {
      return 'Too many attempts. Please wait a moment and try again.';
    }
    return e.message;
  }

  String _mapDioError(DioException e) {
    final data = e.response?.data;
    if (data is Map<String, dynamic>) {
      final detail = data['detail'];
      if (detail is Map<String, dynamic> && detail['message'] != null) {
        return detail['message'].toString();
      }
      if (detail is String && detail.isNotEmpty) {
        return detail;
      }
    }
    if (e.type == DioExceptionType.connectionTimeout ||
        e.type == DioExceptionType.receiveTimeout ||
        e.type == DioExceptionType.connectionError) {
      return 'Unable to reach the BakeBridge authentication server. Please verify the API is running.';
    }
    return 'Authentication verification failed (${e.response?.statusCode ?? 'network error'}).';
  }
}
