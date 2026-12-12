import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:bakebridge_admin/core/theme/app_theme.dart';
import 'package:bakebridge_admin/features/auth/data/models/admin_user.dart';
import 'package:bakebridge_admin/features/auth/presentation/providers/auth_provider.dart';
import 'package:bakebridge_admin/features/auth/presentation/widgets/bakebridge_logo.dart';

class DashboardPage extends ConsumerWidget {
  const DashboardPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authControllerProvider);
    final summaryAsync = ref.watch(dashboardSummaryProvider);
    final admin = authState.adminUser;

    return LayoutBuilder(
      builder: (context, constraints) {
        final isDesktopOrTablet = constraints.maxWidth >= 900;

        if (isDesktopOrTablet) {
          return Scaffold(
            backgroundColor: BakeBridgeColors.background,
            body: Row(
              children: [
                _DashboardSidebar(
                  admin: admin,
                  isBusy: authState.isBusy,
                  onSignOut: () =>
                      ref.read(authControllerProvider.notifier).signOut(),
                ),
                Expanded(
                  child: _DashboardMainArea(
                    admin: admin,
                    isBusy: authState.isBusy,
                    summaryAsync: summaryAsync,
                    onSignOut: () =>
                        ref.read(authControllerProvider.notifier).signOut(),
                    onRefresh: () => ref.invalidate(dashboardSummaryProvider),
                  ),
                ),
              ],
            ),
          );
        }

        return Scaffold(
          backgroundColor: BakeBridgeColors.background,
          appBar: AppBar(
            backgroundColor: BakeBridgeColors.card,
            surfaceTintColor: Colors.transparent,
            elevation: 0,
            titleSpacing: 0,
            title: const Row(
              children: [
                BakeBridgeLogo(height: 36),
                SizedBox(width: 10),
                Text(
                  'Admin Portal',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: BakeBridgeColors.text,
                  ),
                ),
              ],
            ),
            actions: [
              IconButton(
                key: const Key('mobile_logout_button'),
                tooltip: 'Sign Out',
                onPressed: authState.isBusy
                    ? null
                    : () => ref.read(authControllerProvider.notifier).signOut(),
                icon: const Icon(
                  Icons.logout_rounded,
                  color: BakeBridgeColors.text,
                ),
              ),
            ],
            bottom: const PreferredSize(
              preferredSize: Size.fromHeight(1),
              child: Divider(height: 1),
            ),
          ),
          drawer: Drawer(
            backgroundColor: BakeBridgeColors.card,
            child: _DashboardSidebar(
              admin: admin,
              isBusy: authState.isBusy,
              onSignOut: () =>
                  ref.read(authControllerProvider.notifier).signOut(),
            ),
          ),
          body: _DashboardMainArea(
            admin: admin,
            isBusy: authState.isBusy,
            summaryAsync: summaryAsync,
            showTopBar: false,
            onSignOut: () =>
                ref.read(authControllerProvider.notifier).signOut(),
            onRefresh: () => ref.invalidate(dashboardSummaryProvider),
          ),
        );
      },
    );
  }
}

class _DashboardSidebar extends StatelessWidget {
  const _DashboardSidebar({
    required this.admin,
    required this.isBusy,
    required this.onSignOut,
  });

  final AdminUser? admin;
  final bool isBusy;
  final VoidCallback onSignOut;

  void _showPlaceholderNotice(BuildContext context, String moduleName) {
    ScaffoldMessenger.of(context).hideCurrentSnackBar();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text('$moduleName will be available in the next release phase.'),
        behavior: SnackBarBehavior.floating,
        backgroundColor: BakeBridgeColors.text,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(BakeBridgeTheme.radius),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Container(
      width: 268,
      decoration: const BoxDecoration(
        color: BakeBridgeColors.card,
        border: Border(
          right: BorderSide(color: BakeBridgeColors.border),
        ),
      ),
      child: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 24, 24, 20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const BakeBridgeLogo(height: 54),
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: BakeBridgeColors.primarySoft,
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Text(
                      'ADMIN PORTAL',
                      style: textTheme.labelSmall?.copyWith(
                        color: BakeBridgeColors.primaryHover,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 0.8,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const Divider(height: 1),
            const SizedBox(height: 16),

            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                children: [
                  _SidebarNavItem(
                    icon: Icons.dashboard_rounded,
                    label: 'Dashboard',
                    isActive: true,
                    onTap: () {},
                  ),
                  const SizedBox(height: 6),
                  _SidebarNavItem(
                    icon: Icons.receipt_long_outlined,
                    label: 'Orders',
                    badge: 'Soon',
                    onTap: () => _showPlaceholderNotice(context, 'Orders'),
                  ),
                  const SizedBox(height: 6),
                  _SidebarNavItem(
                    icon: Icons.storefront_outlined,
                    label: 'Bakers',
                    badge: 'Soon',
                    onTap: () => _showPlaceholderNotice(context, 'Bakers'),
                  ),
                  const SizedBox(height: 6),
                  _SidebarNavItem(
                    icon: Icons.cake_outlined,
                    label: 'Catalog',
                    badge: 'Soon',
                    onTap: () => _showPlaceholderNotice(context, 'Catalog'),
                  ),
                  const SizedBox(height: 6),
                  _SidebarNavItem(
                    icon: Icons.bar_chart_rounded,
                    label: 'Analytics',
                    badge: 'Soon',
                    onTap: () => _showPlaceholderNotice(context, 'Analytics'),
                  ),
                ],
              ),
            ),

            const Divider(height: 1),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (admin != null) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: BakeBridgeColors.background,
                        borderRadius: BorderRadius.circular(
                          BakeBridgeTheme.radius,
                        ),
                        border: Border.all(color: BakeBridgeColors.border),
                      ),
                      child: Row(
                        children: [
                          CircleAvatar(
                            radius: 18,
                            backgroundColor: BakeBridgeColors.primary,
                            child: Text(
                              admin!.initials,
                              style: const TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                                fontSize: 13,
                              ),
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  admin!.fullName,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: textTheme.labelLarge?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                Text(
                                  admin!.email,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: textTheme.bodySmall?.copyWith(
                                    color: BakeBridgeColors.textMuted,
                                    fontSize: 11.5,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                  ],
                  OutlinedButton.icon(
                    key: const Key('sidebar_logout_button'),
                    onPressed: isBusy ? null : onSignOut,
                    icon: const Icon(Icons.logout_rounded, size: 18),
                    label: const Text('Sign Out'),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SidebarNavItem extends StatelessWidget {
  const _SidebarNavItem({
    required this.icon,
    required this.label,
    required this.onTap,
    this.isActive = false,
    this.badge,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool isActive;
  final String? badge;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Material(
      color: isActive ? BakeBridgeColors.primarySoft : Colors.transparent,
      borderRadius: BorderRadius.circular(BakeBridgeTheme.radius),
      child: InkWell(
        borderRadius: BorderRadius.circular(BakeBridgeTheme.radius),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
          child: Row(
            children: [
              Icon(
                icon,
                size: 20,
                color: isActive
                    ? BakeBridgeColors.primaryHover
                    : BakeBridgeColors.textMuted,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  label,
                  style: textTheme.bodyMedium?.copyWith(
                    fontWeight: isActive ? FontWeight.w800 : FontWeight.w600,
                    color: isActive
                        ? BakeBridgeColors.text
                        : BakeBridgeColors.textMuted,
                  ),
                ),
              ),
              if (badge != null)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: BakeBridgeColors.secondarySoft,
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    badge!,
                    style: textTheme.labelSmall?.copyWith(
                      color: BakeBridgeColors.secondaryAccent,
                      fontWeight: FontWeight.w800,
                      fontSize: 10.5,
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DashboardMainArea extends StatelessWidget {
  const _DashboardMainArea({
    required this.admin,
    required this.isBusy,
    required this.summaryAsync,
    required this.onSignOut,
    required this.onRefresh,
    this.showTopBar = true,
  });

  final AdminUser? admin;
  final bool isBusy;
  final AsyncValue<DashboardSummary> summaryAsync;
  final VoidCallback onSignOut;
  final VoidCallback onRefresh;
  final bool showTopBar;

  String _formatDate(DateTime? dt) {
    if (dt == null) return 'First active session';
    final local = dt.toLocal();
    final month = local.month.toString().padLeft(2, '0');
    final day = local.day.toString().padLeft(2, '0');
    final hour = local.hour.toString().padLeft(2, '0');
    final minute = local.minute.toString().padLeft(2, '0');
    return '${local.year}-$month-$day $hour:$minute';
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return Column(
      children: [
        if (showTopBar)
          Container(
            height: 76,
            padding: const EdgeInsets.symmetric(horizontal: 28),
            decoration: const BoxDecoration(
              color: BakeBridgeColors.card,
              border: Border(
                bottom: BorderSide(color: BakeBridgeColors.border),
              ),
            ),
            child: Row(
              children: [
                Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Admin Dashboard',
                      style: textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    Text(
                      'Protected BakeBridge Operations Workspace',
                      style: textTheme.bodySmall?.copyWith(
                        color: BakeBridgeColors.textMuted,
                      ),
                    ),
                  ],
                ),
                const Spacer(),
                if (admin != null) ...[
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: BakeBridgeColors.successSoft,
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.verified_user_outlined,
                          size: 15,
                          color: BakeBridgeColors.success,
                        ),
                        const SizedBox(width: 6),
                        Text(
                          admin!.displayRole,
                          style: textTheme.labelMedium?.copyWith(
                            color: BakeBridgeColors.success,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 14),
                ],
                OutlinedButton.icon(
                  key: const Key('topbar_logout_button'),
                  onPressed: isBusy ? null : onSignOut,
                  icon: const Icon(Icons.logout_rounded, size: 17),
                  label: const Text('Logout'),
                ),
              ],
            ),
          ),

        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(28),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1120),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // Administrator Profile Overview Card
                    Container(
                      padding: const EdgeInsets.all(28),
                      decoration: BoxDecoration(
                        color: BakeBridgeColors.card,
                        borderRadius: BorderRadius.circular(
                          BakeBridgeTheme.radius,
                        ),
                        border: Border.all(color: BakeBridgeColors.border),
                        boxShadow: BakeBridgeTheme.softShadow,
                      ),
                      child: Wrap(
                        spacing: 24,
                        runSpacing: 20,
                        alignment: WrapAlignment.spaceBetween,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              CircleAvatar(
                                radius: 28,
                                backgroundColor: BakeBridgeColors.primarySoft,
                                child: Text(
                                  admin?.initials ?? 'A',
                                  style: textTheme.titleMedium?.copyWith(
                                    color: BakeBridgeColors.primaryHover,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 16),
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    'Welcome, ${admin?.fullName ?? 'Administrator'}',
                                    style: textTheme.headlineSmall?.copyWith(
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    admin?.email ?? '',
                                    style: textTheme.bodyMedium?.copyWith(
                                      color: BakeBridgeColors.textMuted,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                          Wrap(
                            spacing: 16,
                            runSpacing: 12,
                            children: [
                              _InfoPill(
                                label: 'Role',
                                value: admin?.displayRole ?? 'Administrator',
                              ),
                              _InfoPill(
                                label: 'Last Verified Login',
                                value: _formatDate(admin?.lastLoginAt),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 24),

                    // Backend Summary & Placeholder Modules
                    summaryAsync.when(
                      loading: () => Container(
                        padding: const EdgeInsets.all(40),
                        decoration: BoxDecoration(
                          color: BakeBridgeColors.card,
                          borderRadius: BorderRadius.circular(
                            BakeBridgeTheme.radius,
                          ),
                          border: Border.all(color: BakeBridgeColors.border),
                        ),
                        child: const Center(
                          child: CircularProgressIndicator(
                            color: BakeBridgeColors.primary,
                          ),
                        ),
                      ),
                      error: (error, _) => Container(
                        padding: const EdgeInsets.all(24),
                        decoration: BoxDecoration(
                          color: BakeBridgeColors.errorSoft,
                          borderRadius: BorderRadius.circular(
                            BakeBridgeTheme.radius,
                          ),
                          border: Border.all(
                            color: BakeBridgeColors.error.withValues(alpha: 0.3),
                          ),
                        ),
                        child: Row(
                          children: [
                            const Icon(
                              Icons.error_outline_rounded,
                              color: BakeBridgeColors.error,
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                error.toString(),
                                style: textTheme.bodyMedium?.copyWith(
                                  color: BakeBridgeColors.error,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            const SizedBox(width: 12),
                            OutlinedButton(
                              onPressed: onRefresh,
                              child: const Text('Retry'),
                            ),
                          ],
                        ),
                      ),
                      data: (summary) => Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Upcoming Modules',
                            style: textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            summary.message,
                            style: textTheme.bodyMedium?.copyWith(
                              color: BakeBridgeColors.textMuted,
                            ),
                          ),
                          const SizedBox(height: 18),
                          LayoutBuilder(
                            builder: (context, gridConstraints) {
                              final columns = gridConstraints.maxWidth >= 760
                                  ? 2
                                  : 1;
                              final cardWidth = columns == 2
                                  ? (gridConstraints.maxWidth - 18) / 2
                                  : gridConstraints.maxWidth;

                              return Wrap(
                                spacing: 18,
                                runSpacing: 18,
                                children: summary.modules.map((module) {
                                  return SizedBox(
                                    width: cardWidth,
                                    child: Container(
                                      padding: const EdgeInsets.all(24),
                                      decoration: BoxDecoration(
                                        color: BakeBridgeColors.card,
                                        borderRadius: BorderRadius.circular(
                                          BakeBridgeTheme.radius,
                                        ),
                                        border: Border.all(
                                          color: BakeBridgeColors.border,
                                        ),
                                        boxShadow: BakeBridgeTheme.softShadow,
                                      ),
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Row(
                                            mainAxisAlignment:
                                                MainAxisAlignment.spaceBetween,
                                            children: [
                                              Container(
                                                padding: const EdgeInsets.all(10),
                                                decoration: BoxDecoration(
                                                  color: BakeBridgeColors
                                                      .primarySoft,
                                                  borderRadius:
                                                      BorderRadius.circular(12),
                                                ),
                                                child: Icon(
                                                  _iconForModule(module.key),
                                                  color:
                                                      BakeBridgeColors.primary,
                                                  size: 22,
                                                ),
                                              ),
                                              Container(
                                                padding:
                                                    const EdgeInsets.symmetric(
                                                  horizontal: 10,
                                                  vertical: 4,
                                                ),
                                                decoration: BoxDecoration(
                                                  color: BakeBridgeColors
                                                      .secondarySoft,
                                                  borderRadius:
                                                      BorderRadius.circular(999),
                                                ),
                                                child: Text(
                                                  'Placeholder',
                                                  style: textTheme.labelSmall
                                                      ?.copyWith(
                                                    color: BakeBridgeColors
                                                        .secondaryAccent,
                                                    fontWeight: FontWeight.w800,
                                                  ),
                                                ),
                                              ),
                                            ],
                                          ),
                                          const SizedBox(height: 16),
                                          Text(
                                            module.title,
                                            style: textTheme.titleMedium
                                                ?.copyWith(
                                              fontWeight: FontWeight.w800,
                                            ),
                                          ),
                                          const SizedBox(height: 6),
                                          Text(
                                            module.description,
                                            style: textTheme.bodyMedium
                                                ?.copyWith(
                                              color: BakeBridgeColors.textMuted,
                                              height: 1.45,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  );
                                }).toList(),
                              );
                            },
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  IconData _iconForModule(String key) {
    switch (key) {
      case 'orders':
        return Icons.receipt_long_outlined;
      case 'bakers':
        return Icons.storefront_outlined;
      case 'catalog':
        return Icons.cake_outlined;
      case 'analytics':
      default:
        return Icons.insights_outlined;
    }
  }
}

class _InfoPill extends StatelessWidget {
  const _InfoPill({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: BakeBridgeColors.background,
        borderRadius: BorderRadius.circular(BakeBridgeTheme.radius),
        border: Border.all(color: BakeBridgeColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: textTheme.labelSmall?.copyWith(
              color: BakeBridgeColors.textMuted,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: textTheme.bodySmall?.copyWith(
              color: BakeBridgeColors.text,
              fontWeight: FontWeight.w800,
            ),
          ),
        ],
      ),
    );
  }
}
