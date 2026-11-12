import { useState } from 'react';
import { Link, router } from 'expo-router';
import { Text, View } from 'react-native';
import ActionButton from '@/components/action-button';
import { AccountPage, AccountField, accountStyles as styles } from '@/components/account-ui';
import { useAccount } from '@/account/provider';
import { AGE_RANGES } from '@/account/domain';
import { useMonitoring } from '@/alerts/provider';

export default function AccountScreen() {
  const { controller, state, configured } = useAccount();
  const monitoring = useMonitoring();
  const [mode, setMode] = useState<'login'|'signup'|'forgot'>('login');
  const [email, setEmail] = useState(''), [password, setPassword] = useState('');
  const [age, setAge] = useState(''), [postal, setPostal] = useState(''), [confirmation, setConfirmation] = useState('');
  const [editing, setEditing] = useState(false), [deleting, setDeleting] = useState(false);
  const submit = async () => {
    if (mode === 'forgot') await controller.recover(email);
    else if (mode === 'signup') await controller.signup(email, password);
    else await controller.login(email, password);
    setPassword('');
  };
  return <AccountPage title={state.stage === 'confirm' ? 'Confirme seu email' : 'Sua conta'}>
    {!configured ? <Text style={styles.body}>Contas ainda não estão configuradas neste build. A consulta manual continua disponível.</Text> : <>
      {state.busy && <Text accessibilityLiveRegion="polite" style={styles.body}>Processando…</Text>}
      {state.message !== '' && <Text accessibilityLiveRegion="polite" style={styles.body}>{state.message}</Text>}
      {state.stage === 'signed_out' && <>
        <Text style={styles.body}>Closed Alpha para participantes com 18 anos ou mais.</Text>
        <AccountField label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoComplete="email" maxLength={254} />
        {mode !== 'forgot' && <AccountField label={mode === 'signup' ? 'Senha (12–128 caracteres)' : 'Senha'} value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} maxLength={128} />}
        <ActionButton disabled={state.busy} label={mode === 'signup' ? 'Criar conta' : mode === 'forgot' ? 'Enviar recuperação' : 'Entrar'} onPress={() => void submit()} />
        <ActionButton disabled={state.busy} secondary label="Reenviar email de confirmação" onPress={() => void controller.confirmation(email)} />
        <ActionButton variant="tertiary" label={mode === 'login' ? 'Criar conta' : 'Já tenho conta'} onPress={() => { setMode(mode === 'login' ? 'signup' : 'login'); setPassword(''); }} />
        <ActionButton variant="tertiary" label="Esqueci minha senha" onPress={() => { setMode('forgot'); setPassword(''); }} />
      </>}
      {state.stage === 'confirm' && <>
        <Text style={styles.body}>Solicite um novo link para confirmar seu email. Abra-o neste aparelho; confira também a pasta de spam.</Text>
        <ActionButton label="Reenviar email de confirmação" disabled={state.busy} loading={state.busy} onPress={() => void controller.resend()} />
        <ActionButton secondary label="Trocar email" onPress={() => { controller.changeEmail(); setMode('signup'); setEmail(''); }} />
        <ActionButton variant="tertiary" label="Já confirmei, entrar" onPress={() => { controller.changeEmail(); setMode('login'); }} />
      </>}
      {state.stage === 'recovery' && <>
        <AccountField label="Nova senha (12–128 caracteres)" value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" autoComplete="new-password" maxLength={128} />
        <ActionButton label="Redefinir senha" disabled={state.busy} onPress={() => { void controller.password(password).then(() => setPassword('')); }} />
      </>}
      {(state.stage === 'profile' || (state.stage === 'ready' && editing)) && <>
        <Text style={styles.body}>Usamos esta informação apenas para entender melhor o perfil agregado dos participantes do Alpha.</Text>
        <Text style={styles.body}>Faixa etária · somente 18+</Text>
        {AGE_RANGES.map(range => <ActionButton key={range} secondary label={range.replace('-', '–')} selected={age === range} onPress={() => setAge(range)} />)}
        <AccountField label="Região aproximada: prefixo de 3 dígitos ou CEP (opcional)" value={postal} onChangeText={setPostal} keyboardType="number-pad" maxLength={9} />
        <Text style={styles.body}>Guardamos somente os três primeiros dígitos. O CEP completo é descartado e não muda sua avaliação.</Text>
        <ActionButton disabled={state.busy} label="Salvar perfil" onPress={() => void controller.save(age, postal).then(() => { if (controller.getSnapshot().stage === 'ready') { setPostal(''); setEditing(false); router.replace('/'); } })} />
      </>}
      {state.stage === 'ready' && !editing && <>
        <Text style={styles.body}>{state.user?.email}</Text>
        <Text style={styles.body}>Faixa etária: {state.profile?.age_range}</Text>
        <Text style={styles.body}>Região aproximada: {state.profile?.cep_prefix ?? 'Não informada'}</Text>
        <ActionButton secondary label="Editar perfil" onPress={() => { setAge(state.profile?.age_range ?? ''); setPostal(state.profile?.cep_prefix ?? ''); setEditing(true); }} />
        <ActionButton secondary label="Alertas" onPress={() => router.push('/alerts')} />
        <Link href="/privacy" style={styles.link}>Privacidade</Link>
        <ActionButton label="Voltar ao início" onPress={() => router.replace('/')} />
      </>}
      {state.user && <>
        <ActionButton label="Sair" secondary disabled={state.busy} onPress={() => void controller.logout().then(() => monitoring.refresh())} />
        <ActionButton variant="tertiary" label="Excluir minha conta" onPress={() => setDeleting(true)} />
        {deleting && <View>
          <Text style={styles.body}>Sua conta, perfil e preferências serão excluídos. Feedback anônimo e dados agregados permanecem. Esta ação não pode ser desfeita.</Text>
          <AccountField label="Digite EXCLUIR para confirmar" value={confirmation} onChangeText={setConfirmation} autoCapitalize="characters" maxLength={7} />
          <ActionButton label="Confirmar exclusão da conta" disabled={state.busy || confirmation !== 'EXCLUIR'} onPress={() => void controller.remove(confirmation).then(() => monitoring.refresh())} />
          <ActionButton label="Cancelar" variant="tertiary" onPress={() => { setDeleting(false); setConfirmation(''); }} />
        </View>}
      </>}
    </>}
  </AccountPage>;
}
