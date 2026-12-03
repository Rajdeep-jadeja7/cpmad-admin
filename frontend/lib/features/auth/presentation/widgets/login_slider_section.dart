import 'dart:async';

import 'package:flutter/material.dart';

import 'package:bakebridge_admin/core/theme/app_theme.dart';

class LoginSlideData {
  const LoginSlideData({
    required this.assetPath,
    required this.heading,
    required this.description,
    required this.fallbackGradient,
    required this.fallbackIcon,
  });

  final String assetPath;
  final String heading;
  final String description;
  final List<Color> fallbackGradient;
  final IconData fallbackIcon;
}

const List<LoginSlideData> kBakeBridgeLoginSlides = [
  LoginSlideData(
    assetPath: 'assets/images/cat-birthday.webp',
    heading: 'Every Celebration Begins with Something Sweet.',
    description: 'Create memorable moments, one cake at a time.',
    fallbackGradient: [Color(0xFF4B2816), Color(0xFF8C4A1D), Color(0xFFD97925)],
    fallbackIcon: Icons.cake_outlined,
  ),
  LoginSlideData(
    assetPath: 'assets/images/cat-chocolate.webp',
    heading: 'Crafted with Care. Managed with Ease.',
    description:
        'Focus on your passion while BakeBridge simplifies your operations.',
    fallbackGradient: [Color(0xFF3E2012), Color(0xFF7A4426), Color(0xFFC46D2E)],
    fallbackIcon: Icons.bakery_dining_outlined,
  ),
  LoginSlideData(
    assetPath: 'assets/images/cat-anniversary.webp',
    heading: 'From Imagination to Celebration.',
    description: "Bring every customer's sweetest ideas to life.",
    fallbackGradient: [Color(0xFF4E2623), Color(0xFF9E445A), Color(0xFFE06D88)],
    fallbackIcon: Icons.auto_awesome_outlined,
  ),
  LoginSlideData(
    assetPath: 'assets/images/cat-black-forest.webp',
    heading: 'Connecting Bakers with Sweet Moments.',
    description:
        'From the first message to the final delivery, everything comes together.',
    fallbackGradient: [Color(0xFF432515), Color(0xFF8B4F24), Color(0xFFE68419)],
    fallbackIcon: Icons.local_shipping_outlined,
  ),
];

class LoginSliderSection extends StatefulWidget {
  const LoginSliderSection({
    super.key,
    this.slides = kBakeBridgeLoginSlides,
    this.autoplayInterval = const Duration(milliseconds: 5500),
  });

  final List<LoginSlideData> slides;
  final Duration autoplayInterval;

  @override
  State<LoginSliderSection> createState() => _LoginSliderSectionState();
}

class _LoginSliderSectionState extends State<LoginSliderSection> {
  int _currentIndex = 0;
  bool _isHovered = false;
  bool _isManualPaused = false;
  Timer? _autoplayTimer;
  Timer? _resumeTimer;

  bool get _isPaused => _isHovered || _isManualPaused;

  @override
  void initState() {
    super.initState();
    _startAutoplayTimer();
  }

  void _startAutoplayTimer() {
    _autoplayTimer?.cancel();
    _autoplayTimer = Timer.periodic(widget.autoplayInterval, (_) {
      if (!mounted || _isPaused || widget.slides.length <= 1) return;
      setState(() {
        _currentIndex = (_currentIndex + 1) % widget.slides.length;
      });
    });
  }

  void _pauseForManualInteraction() {
    _resumeTimer?.cancel();
    if (!_isManualPaused) {
      setState(() {
        _isManualPaused = true;
      });
    }
    _resumeTimer = Timer(const Duration(seconds: 8), () {
      if (!mounted) return;
      setState(() {
        _isManualPaused = false;
      });
    });
  }

  void _goToSlide(int index) {
    if (index < 0 || index >= widget.slides.length) return;
    _pauseForManualInteraction();
    setState(() {
      _currentIndex = index;
    });
  }

  void _nextSlide() {
    _goToSlide((_currentIndex + 1) % widget.slides.length);
  }

  void _previousSlide() {
    _goToSlide(
      (_currentIndex - 1 + widget.slides.length) % widget.slides.length,
    );
  }

  @override
  void dispose() {
    _autoplayTimer?.cancel();
    _resumeTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final slide = widget.slides[_currentIndex];
    final textTheme = Theme.of(context).textTheme;

    return MouseRegion(
      onEnter: (_) => setState(() => _isHovered = true),
      onExit: (_) => setState(() => _isHovered = false),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(BakeBridgeTheme.radius),
        child: Stack(
          fit: StackFit.expand,
          children: [
            // Crossfading background photograph
            AnimatedSwitcher(
              duration: const Duration(milliseconds: 700),
              switchInCurve: Curves.easeInOut,
              switchOutCurve: Curves.easeInOut,
              layoutBuilder: (currentChild, previousChildren) {
                return Stack(
                  fit: StackFit.expand,
                  children: [
                    ...previousChildren,
                    ?currentChild,
                  ],
                );
              },
              child: _SlideBackgroundImage(
                key: ValueKey<String>(slide.assetPath),
                slide: slide,
              ),
            ),

            // Subtle dark warm gradient overlay for readable white typography
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  stops: [0.0, 0.45, 1.0],
                  colors: [
                    Color(0x33241208),
                    Color(0x4D241208),
                    Color(0xD9241208),
                  ],
                ),
              ),
            ),

            // Top badge & subtle pause indicator
            Positioned(
              top: 28,
              left: 32,
              right: 32,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 8,
                    ),
                    decoration: BoxDecoration(
                      color: Colors.black.withValues(alpha: 0.28),
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: Colors.white.withValues(alpha: 0.22),
                      ),
                    ),
                    child: Text(
                      'BakeBridge Admin',
                      style: textTheme.labelMedium?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.4,
                      ),
                    ),
                  ),
                  if (_isPaused)
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 6,
                      ),
                      decoration: BoxDecoration(
                        color: Colors.black.withValues(alpha: 0.28),
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(
                            Icons.pause_rounded,
                            size: 14,
                            color: Colors.white70,
                          ),
                          const SizedBox(width: 4),
                          Text(
                            'Paused',
                            style: textTheme.labelSmall?.copyWith(
                              color: Colors.white70,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),

            // Bottom typography & controls
            Positioned(
              left: 36,
              right: 36,
              bottom: 36,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  AnimatedSwitcher(
                    duration: const Duration(milliseconds: 550),
                    switchInCurve: Curves.easeOutCubic,
                    switchOutCurve: Curves.easeInCubic,
                    transitionBuilder: (child, animation) {
                      return FadeTransition(
                        opacity: animation,
                        child: child,
                      );
                    },
                    child: Column(
                      key: ValueKey<int>(_currentIndex),
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          slide.heading,
                          style: textTheme.headlineMedium?.copyWith(
                            color: Colors.white,
                            fontWeight: FontWeight.w800,
                            height: 1.2,
                            letterSpacing: -0.3,
                          ),
                        ),
                        const SizedBox(height: 12),
                        Text(
                          slide.description,
                          style: textTheme.bodyLarge?.copyWith(
                            color: Colors.white.withValues(alpha: 0.9),
                            fontWeight: FontWeight.w500,
                            height: 1.45,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 28),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      // Minimal pill indicators
                      Row(
                        children: List.generate(widget.slides.length, (index) {
                          final isActive = index == _currentIndex;
                          return Semantics(
                            button: true,
                            label: 'Go to slide ${index + 1}',
                            child: GestureDetector(
                              onTap: () => _goToSlide(index),
                              child: MouseRegion(
                                cursor: SystemMouseCursors.click,
                                child: AnimatedContainer(
                                  duration: const Duration(milliseconds: 280),
                                  curve: Curves.easeOut,
                                  margin: const EdgeInsets.only(right: 8),
                                  width: isActive ? 28 : 8,
                                  height: 8,
                                  decoration: BoxDecoration(
                                    color: isActive
                                        ? BakeBridgeColors.primary
                                        : Colors.white.withValues(alpha: 0.45),
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                ),
                              ),
                            ),
                          );
                        }),
                      ),

                      // Manual prev/next arrows
                      Row(
                        children: [
                          _SliderNavButton(
                            icon: Icons.arrow_back_rounded,
                            tooltip: 'Previous slide',
                            onPressed: _previousSlide,
                          ),
                          const SizedBox(width: 10),
                          _SliderNavButton(
                            icon: Icons.arrow_forward_rounded,
                            tooltip: 'Next slide',
                            onPressed: _nextSlide,
                          ),
                        ],
                      ),
                    ],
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

class _SlideBackgroundImage extends StatelessWidget {
  const _SlideBackgroundImage({
    super.key,
    required this.slide,
  });

  final LoginSlideData slide;

  @override
  Widget build(BuildContext context) {
    return Image.asset(
      slide.assetPath,
      fit: BoxFit.cover,
      errorBuilder: (context, _, _) {
        return Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: slide.fallbackGradient,
            ),
          ),
          child: Center(
            child: Container(
              width: 112,
              height: 112,
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.08),
                shape: BoxShape.circle,
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.16),
                ),
              ),
              child: Icon(
                slide.fallbackIcon,
                size: 46,
                color: Colors.white.withValues(alpha: 0.65),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SliderNavButton extends StatelessWidget {
  const _SliderNavButton({
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: Material(
        color: Colors.white.withValues(alpha: 0.16),
        shape: CircleBorder(
          side: BorderSide(color: Colors.white.withValues(alpha: 0.25)),
        ),
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onPressed,
          child: SizedBox(
            width: 40,
            height: 40,
            child: Icon(
              icon,
              size: 18,
              color: Colors.white,
            ),
          ),
        ),
      ),
    );
  }
}
