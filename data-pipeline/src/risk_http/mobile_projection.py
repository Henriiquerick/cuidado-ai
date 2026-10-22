"""Allowlisted transport projection; the internal query contract stays unchanged."""

MOBILE_CONTRACT_VERSION = '1.0.0'
DISCLAIMER = ('Índices representam concentração histórica relativa. '
              'Não representam probabilidade de crime ou chance de vitimização.')


def project_mobile(assessment):
    def scope(name):
        value = assessment[name]
        return None if value is None else {
            'index': value['index'], 'confidence': value['confidence']}

    return {
        'contract_version': MOBILE_CONTRACT_VERSION,
        'status': assessment['status'],
        'reference': {'start': assessment['reference_start'], 'end': assessment['reference_end']},
        'overall': scope('overall'), 'theft': scope('theft'), 'robbery': scope('robbery'),
        'disclaimer': DISCLAIMER,
    }
