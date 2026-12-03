import 'package:flutter/material.dart';

import 'package:bakebridge_admin/core/theme/app_theme.dart';
import 'package:bakebridge_admin/features/auth/presentation/widgets/login_form_section.dart';
import 'package:bakebridge_admin/features/auth/presentation/widgets/login_slider_section.dart';

class LoginPage extends StatelessWidget {
  const LoginPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: BakeBridgeColors.background,
      body: LayoutBuilder(
        builder: (context, constraints) {
          final width = constraints.maxWidth;
          final isDesktop = width >= 1024;
          final isTablet = width >= 720 && width < 1024;

          if (isDesktop || isTablet) {
            final sliderFlex = isDesktop ? 52 : 45;
            final formFlex = 100 - sliderFlex;
            return Row(
              children: [
                Expanded(
                  flex: sliderFlex,
                  child: const Padding(
                    padding: EdgeInsets.all(20),
                    child: LoginSliderSection(),
                  ),
                ),
                Expanded(
                  flex: formFlex,
                  child: Center(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 32,
                        vertical: 32,
                      ),
                      child: const LoginFormSection(),
                    ),
                  ),
                ),
              ],
            );
          }

          // Mobile layout: prioritize the login form cleanly
          return SafeArea(
            child: Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.symmetric(
                  horizontal: 20,
                  vertical: 28,
                ),
                child: const LoginFormSection(),
              ),
            ),
          );
        },
      ),
    );
  }
}
