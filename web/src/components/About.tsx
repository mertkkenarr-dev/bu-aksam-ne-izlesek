import * as Dialog from '@radix-ui/react-dialog';

/** Final test, opened once on people the model never saw: reports/final_exam.json. */
const RESULTS = [
  { who: 'Tek kişi', of: '100 kişiden', ours: 88, popular: 82 },
  { who: 'İki kişi, ikisi de', of: '100 çiftten', ours: 70, popular: 66 },
];

export function About() {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="link">Nasıl yapıldı?</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-shade" />
        <Dialog.Content className="dialog" aria-describedby={undefined}>
          <Dialog.Title className="dialog-title">Nasıl yapıldı?</Dialog.Title>
          <p>Film seçmek bazen filmi izlemekten uzun sürüyor. İki kişi olunca daha da zor. Bu siteyi, ikinizin de seveceği filmi bulmak için yaptım.</p>

          <h3>Film nasıl seçiliyor?</h3>
          <ol>
            <li>Sevdiğin en az beş filmi yakıyorsun.</li>
            <li>Model, benzer zevkteki insanların neleri sevdiğine bakıyor ve binlerce film için “bunu sever misin?” diye tahmin yapıyor.</li>
            <li>İki kişiyseniz ikinizin de sevme ihtimali yüksek filmleri öne alıyor.</li>
            <li>Üç film çıkıyor. Az bilinen bir film, ancak model ona da güveniyorsa listeye giriyor.</li>
          </ol>

          <h3>Model bunu nereden biliyor?</h3>
          <p>
            Yaklaşık 200 bin kişinin MovieLens’te verdiği 32 milyon puandan ve izleyicilerin yazdığı etiketlerden öğrendi. İçinde küçük bir sinir ağı var. Daha karmaşık bir model
            de denedim, ölçülebilir bir fark yaratmadı. Ben de basit olanı seçtim.
          </p>

          <h3>Gerçekten işe yarıyor mu?</h3>
          <p>Modelin hiç görmediği kişilerde bir kez sınadım:</p>
          <table>
            <thead>
              <tr>
                <th scope="col">İlk önerilen filmi sevenler</th>
                <th scope="col">Bu site</th>
                <th scope="col">Herkese en sevilen filmi önerseydim</th>
              </tr>
            </thead>
            <tbody>
              {RESULTS.map(r => (
                <tr key={r.who}>
                  <th scope="row">
                    {r.who}
                    <small>{r.of}</small>
                  </th>
                  <td className="ours">{r.ours}</td>
                  <td>{r.popular}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h3>Neyi bilmiyor?</h3>
          <ul>
            <li>Sınavdaki çiftler gerçek çift değil, rastgele eşleştirdiğim kişiler.</li>
            <li>Yalnızca insanların izleyip puanladığı filmlerde ölçebildim. Az bilinen filmlerde yüzdeler fazla iyimser olabilir.</li>
            <li>2023’ten sonraki filmler yok.</li>
            <li>Korku filmlerinde aynı filmler sık çıkıyor.</li>
            <li>“Komik”, “kanlı sahne var” gibi etiketler eksik olabilir.</li>
          </ul>

          <h3>Seçtiklerim nereye gidiyor?</h3>
          <p>Hiçbir yere. Hesap senin cihazında yapılıyor. Davet bağlantısı gönderirsen adın ve seçtiğin filmler o bağlantının içinde gider.</p>

          <p className="fine">Mert Safa Kenar. Veri: MovieLens 32M (Harper ve Konstan, 2015) ve Wikidata.</p>
          <Dialog.Close className="button">Kapat</Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
