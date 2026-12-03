import 'package:flutter/material.dart';

class BakeBridgeLogo extends StatelessWidget {
  const BakeBridgeLogo({
    super.key,
    this.height = 72,
  });

  final double height;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'BakeBridge logo',
      image: true,
      child: Image.asset(
        'assets/images/logo.webp',
        height: height,
        fit: BoxFit.contain,
        filterQuality: FilterQuality.high,
      ),
    );
  }
}
