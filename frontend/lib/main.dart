import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_web_plugins/url_strategy.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:bakebridge_admin/core/config/app_config.dart';
import 'package:bakebridge_admin/core/router/app_router.dart';
import 'package:bakebridge_admin/core/theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  usePathUrlStrategy();

  if (AppConfig.isSupabaseConfigured) {
    await Supabase.initialize(
      url: AppConfig.supabaseUrl,
      publishableKey: AppConfig.supabaseAnonKey,
      authOptions: const FlutterAuthClientOptions(
        authFlowType: AuthFlowType.pkce,
        autoRefreshToken: true,
      ),
    );
  }

  runApp(const ProviderScope(child: BakeBridgeAdminApp()));
}

class BakeBridgeAdminApp extends ConsumerWidget {
  const BakeBridgeAdminApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);

    return MaterialApp.router(
      title: 'BakeBridge Admin',
      debugShowCheckedModeBanner: false,
      theme: BakeBridgeTheme.light(),
      routerConfig: router,
    );
  }
}
