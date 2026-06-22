import styles from './Footer.module.css';
import { useLanguage } from './i18n/useLanguage';

export function Footer() {
  const { t } = useLanguage();
  return (
    <footer className={styles.footer}>
      <p>
        {t('footer.madeWith')} ❤️
      </p>
    </footer>
  );
}
