import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:bakebridge_admin/core/config/app_config.dart';

class ApiClient {
  ApiClient({
    required SupabaseClient? supabaseClient,
    VoidCallback? onSessionInvalidated,
    String? baseUrl,
  })  : _supabase = supabaseClient,
        _onSessionInvalidated = onSessionInvalidated {
    _dio = Dio(
      BaseOptions(
        baseUrl: (baseUrl ?? AppConfig.apiBaseUrl).replaceAll(RegExp(r'/+$'), ''),
        connectTimeout: const Duration(seconds: 15),
        receiveTimeout: const Duration(seconds: 15),
        headers: const {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
      ),
    );

    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: _handleRequest,
        onError: _handleError,
      ),
    );
  }

  final SupabaseClient? _supabase;
  final VoidCallback? _onSessionInvalidated;
  late final Dio _dio;

  Dio get dio => _dio;

  Future<void> _handleRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    final client = _supabase;
    if (client != null) {
      var session = client.auth.currentSession;
      if (session != null && _shouldRefresh(session)) {
        try {
          final refreshed = await client.auth.refreshSession();
          session = refreshed.session ?? client.auth.currentSession;
        } catch (_) {
          // Proceed with existing token; backend 401 handler will invalidate if expired.
        }
      }
      if (session != null) {
        options.headers['Authorization'] = 'Bearer ${session.accessToken}';
      }
    }
    handler.next(options);
  }

  Future<void> _handleError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final statusCode = err.response?.statusCode;
    final alreadyRetried = err.requestOptions.extra['retried'] == true;

    if (statusCode == 401 && !alreadyRetried && _supabase != null) {
      try {
        final refreshed = await _supabase.auth.refreshSession();
        final newSession = refreshed.session;
        if (newSession != null && newSession.accessToken.isNotEmpty) {
          final retryOptions = err.requestOptions;
          retryOptions.extra['retried'] = true;
          retryOptions.headers['Authorization'] = 'Bearer ${newSession.accessToken}';
          final response = await _dio.fetch<dynamic>(retryOptions);
          handler.resolve(response);
          return;
        }
      } catch (_) {
        // Fall through to session invalidation.
      }
      _onSessionInvalidated?.call();
    } else if (statusCode == 401) {
      _onSessionInvalidated?.call();
    }

    handler.next(err);
  }

  bool _shouldRefresh(Session session) {
    if (session.isExpired) return true;
    final expiresAt = session.expiresAt;
    if (expiresAt == null) return false;
    final expiry = DateTime.fromMillisecondsSinceEpoch(expiresAt * 1000, isUtc: true);
    return expiry.difference(DateTime.now().toUtc()) <= const Duration(seconds: 30);
  }
}
